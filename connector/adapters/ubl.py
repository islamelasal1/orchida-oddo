"""Shared UBL 2.1 Invoice/CreditNote builder (ZATCA / FTA PINT / DGI / OTA)."""
from __future__ import annotations

import xml.etree.ElementTree as ET

CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
CAC = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"


def _el(parent, ns, tag, text=None, **attrs):
    e = ET.SubElement(parent, f"{{{ns}}}{tag}", {k: str(v) for k, v in attrs.items()})
    if text is not None:
        e.text = str(text)
    return e


def build_ubl(canonical: dict, company, mapped_lines: list[dict], mapped_payment: str) -> str:
    is_credit = canonical["doc_type"] == "credit_note"
    root_tag = "CreditNote" if is_credit else "Invoice"
    line_tag = "CreditNoteLine" if is_credit else "InvoiceLine"
    qty_tag = "CreditedQuantity" if is_credit else "InvoicedQuantity"
    default_ns = f"urn:oasis:names:specification:ubl:schema:xsd:{root_tag}-2"
    root = ET.Element(f"{{{default_ns}}}{root_tag}")
    _el(root, CBC, "ProfileID", "reporting:1.0")
    _el(root, CBC, "ID", canonical["name"])
    _el(root, CBC, "IssueDate", canonical["issue_date"])
    if canonical.get("due_date"):
        _el(root, CBC, "DueDate", canonical["due_date"])
    _el(root, CBC, "InvoiceTypeCode", "381" if is_credit else "380")
    _el(root, CBC, "DocumentCurrencyCode", canonical["currency"])
    if canonical.get("purchase_order"):
        _el(root, CBC, "OrderReference", canonical["purchase_order"])

    # Supplier
    supplier = _el(root, CAC, "AccountingSupplierParty")
    party = _el(supplier, CAC, "Party")
    pid = _el(party, CAC, "PartyIdentification")
    _el(pid, CBC, "ID", company.tax_registration_number, schemeID="TIN")
    pname = _el(party, CAC, "PartyName")
    _el(pname, CBC, "Name", company.legal_name or company.name)
    postal = _el(party, CAC, "PostalAddress")
    country = _el(postal, CAC, "Country")
    _el(country, CBC, "IdentificationCode", company.country_code)
    ptx = _el(party, CAC, "PartyTaxScheme")
    _el(ptx, CBC, "CompanyID", company.tax_registration_number)
    ts = _el(ptx, CAC, "TaxScheme")
    _el(ts, CBC, "ID", "VAT")
    ple = _el(party, CAC, "PartyLegalEntity")
    _el(ple, CBC, "RegistrationName", company.legal_name or company.name)

    # Customer
    customer = _el(root, CAC, "AccountingCustomerParty")
    cparty = _el(customer, CAC, "Party")
    cp_id = _el(cparty, CAC, "PartyIdentification")
    _el(cp_id, CBC, "ID", canonical["partner"].get("vat") or "N/A", schemeID="TIN")
    cpn = _el(cparty, CAC, "PartyName")
    _el(cpn, CBC, "Name", canonical["partner"]["name"])
    cpostal = _el(cparty, CAC, "PostalAddress")
    if canonical["partner"].get("address"):
        _el(cpostal, CBC, "StreetName", canonical["partner"]["address"])
    cc = _el(cpostal, CAC, "Country")
    _el(cc, CBC, "IdentificationCode", canonical["partner"].get("country", company.country_code))
    cple = _el(cparty, CAC, "PartyLegalEntity")
    _el(cple, CBC, "RegistrationName", canonical["partner"]["name"])

    # Payment
    pm = _el(root, CAC, "PaymentMeans")
    _el(pm, CBC, "PaymentMeansCode", mapped_payment)
    if canonical.get("due_date"):
        _el(pm, CBC, "PaymentDueDate", canonical["due_date"])

    # Tax total
    tax_total = _el(root, CAC, "TaxTotal")
    _el(tax_total, CBC, "TaxAmount", f"{canonical['amount_tax']:.2f}", currencyID=canonical["currency"])
    by_code: dict[str, dict] = {}
    for ml in mapped_lines:
        agg = by_code.setdefault(ml["tax_code"], {"base": 0.0, "tax": 0.0, "rate": ml["tax_rate"]})
        agg["base"] += ml["net"]
        agg["tax"] += ml["tax_amount"]
    for code, agg in by_code.items():
        sub = _el(tax_total, CAC, "TaxSubtotal")
        _el(sub, CBC, "TaxableAmount", f"{agg['base']:.2f}", currencyID=canonical["currency"])
        _el(sub, CBC, "TaxAmount", f"{agg['tax']:.2f}", currencyID=canonical["currency"])
        cat = _el(sub, CAC, "TaxCategory")
        _el(cat, CBC, "ID", code)
        _el(cat, CBC, "Percent", f"{agg['rate']:.2f}")
        scheme = _el(cat, CAC, "TaxScheme")
        _el(scheme, CBC, "ID", "VAT")

    # Monetary totals
    lmt = _el(root, CAC, "LegalMonetaryTotal")
    _el(lmt, CBC, "LineExtensionAmount", f"{canonical['amount_untaxed']:.2f}", currencyID=canonical["currency"])
    _el(lmt, CBC, "TaxExclusiveAmount", f"{canonical['amount_untaxed']:.2f}", currencyID=canonical["currency"])
    _el(lmt, CBC, "TaxInclusiveAmount", f"{canonical['amount_total']:.2f}", currencyID=canonical["currency"])
    _el(lmt, CBC, "PayableAmount", f"{canonical['amount_total']:.2f}", currencyID=canonical["currency"])

    # Lines
    for i, ml in enumerate(mapped_lines, start=1):
        line = _el(root, CAC, line_tag)
        _el(line, CBC, "ID", str(i))
        _el(line, CBC, qty_tag, f"{ml['quantity']:g}", unitCode=ml["uom_code"])
        _el(line, CBC, "LineExtensionAmount", f"{ml['net']:.2f}", currencyID=canonical["currency"])
        item = _el(line, CAC, "Item")
        _el(item, CBC, "Name", ml["name"])
        if ml.get("product_code"):
            sid = _el(item, CAC, "SellersItemIdentification")
            _el(sid, CBC, "ID", ml["product_code"])
        ctc = _el(item, CAC, "ClassifiedTaxCategory")
        _el(ctc, CBC, "ID", ml["tax_code"])
        _el(ctc, CBC, "Percent", f"{ml['tax_rate']:.2f}")
        scheme2 = _el(ctc, CAC, "TaxScheme")
        _el(scheme2, CBC, "ID", "VAT")
        price = _el(line, CAC, "Price")
        _el(price, CBC, "PriceAmount", f"{ml['unit_price']:.4f}", currencyID=canonical["currency"])
        if ml.get("discount_pct"):
            allowance = _el(line, CAC, "AllowanceCharge")
            _el(allowance, CBC, "ChargeIndicator", "false")
            _el(allowance, CBC, "MultiplierFactorNumeric", f"{ml['discount_pct']:g}")
            _el(allowance, CBC, "Amount", f"{ml['discount_amount']:.2f}", currencyID=canonical["currency"])

    ET.register_namespace("", default_ns)
    ET.register_namespace("cbc", CBC)
    ET.register_namespace("cac", CAC)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")
