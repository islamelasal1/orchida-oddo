"""Shared UBL 2.1 Invoice/CreditNote builder with per-country profiles.

Profiles (verified against the authorities' published specifications):
  * SA  — ZATCA Fatoora Phase 2: InvoiceTypeCode 388 + @name transaction code,
          UUID, IssueTime, ICV + PIH AdditionalDocumentReference, QR reference.
          The cryptographic stamp / final TLV QR / clearance are produced by the
          Orchida ZATCA module (CSID, C14N1.1 hash, ECDSA secp256k1) — the
          connector emits the signed-ready structure with the chain inputs.
  * AE  — UAE PINT AE: CustomizationID urn:peppol:pint:billing-1@ae-1,
          ProfileID urn:peppol:bis:billing, endpoint scheme 0235, TaxCurrencyCode AED.
  * OM  — Oman PINT OM (Peppol): CustomizationID urn:peppol:pint:billing-1@om-1.
  * MA  — Morocco DGI: EN 16931 base (national profile pending the implementing
          decree); ICE carried as the party identifier.

Element order follows the UBL 2.1 Invoice/CreditNote schema sequence.
"""
from __future__ import annotations

import uuid
import xml.etree.ElementTree as ET

CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
CAC = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
EXT = "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2"

# ZATCA genesis Previous Invoice Hash (BR-KSA-26): base64 of the hex SHA-256 of "0".
ZATCA_DEFAULT_PIH = "NWZlY2ViNjZmZmM4NmYzOGQ5NTI3ODZjNmQ2OTZjNzljMmRiYzIzOWRkNGU5MWI0NjcyOWQ3M2EyN2ZiNTdlOQ=="

PROFILES = {
    "SA": {"profile_id": "reporting:1.0", "type_code": "388", "zatca": True},
    "AE": {"customization_id": "urn:peppol:pint:billing-1@ae-1", "profile_id": "urn:peppol:bis:billing",
           "endpoint_scheme": "0235", "tax_currency": "AED"},
    "OM": {"customization_id": "urn:peppol:pint:billing-1@om-1", "profile_id": "urn:peppol:bis:billing"},
    "MA": {"customization_id": "urn:cen.eu:en16931:2017", "profile_id": "urn:cen.eu:en16931:2017",
           "party_scheme": "ICE"},
}


def _el(parent, ns, tag, text=None, **attrs):
    e = ET.SubElement(parent, f"{{{ns}}}{tag}", {k: str(v) for k, v in attrs.items()})
    if text is not None:
        e.text = str(text)
    return e


def _postal(parent, country: str, *, street="", building="", plot="", district="",
            city="", region="", postal_code="", national=False):
    """PostalAddress in UBL 2.1 sequence. national=True emits the full ZATCA
    seller/buyer address (KSA-3/KSA-4): 4-digit building & plot, 5-digit postal
    zone, district (CitySubdivisionName). Missing values use neutral slots that
    provisioning must replace with the registered national address."""
    if national:
        _el(parent, CBC, "StreetName", street or "N/A")
        _el(parent, CBC, "BuildingNumber", building or "0000")
        _el(parent, CBC, "PlotIdentification", plot or building or "0000")
        _el(parent, CBC, "CitySubdivisionName", district or "N/A")
        _el(parent, CBC, "CityName", city or "N/A")
        _el(parent, CBC, "PostalZone", postal_code or "00000")
        if region:
            _el(parent, CBC, "CountrySubentity", region)
    else:
        if street:
            _el(parent, CBC, "StreetName", street)
        if district:
            _el(parent, CBC, "CitySubdivisionName", district)
        if city:
            _el(parent, CBC, "CityName", city)
        if postal_code:
            _el(parent, CBC, "PostalZone", postal_code)
        if region:
            _el(parent, CBC, "CountrySubentity", region)
    c = _el(parent, CAC, "Country")
    _el(c, CBC, "IdentificationCode", country)


def build_ubl(canonical: dict, company, mapped_lines: list[dict], mapped_payment: str) -> str:
    country = company.country_code
    prof = PROFILES.get(country, {})
    is_zatca = prof.get("zatca", False)
    is_credit = canonical["doc_type"] == "credit_note"
    root_tag = "CreditNote" if is_credit else "Invoice"
    line_tag = "CreditNoteLine" if is_credit else "InvoiceLine"
    qty_tag = "CreditedQuantity" if is_credit else "InvoicedQuantity"
    default_ns = f"urn:oasis:names:specification:ubl:schema:xsd:{root_tag}-2"
    root = ET.Element(f"{{{default_ns}}}{root_tag}")

    # --- ZATCA UBLExtensions slot (first child): the XAdES cryptographic stamp
    #     is inserted here by the Orchida ZATCA module after C14N1.1 hashing and
    #     ECDSA secp256k1 signing with the unit's CSID. ---
    if is_zatca:
        exts = _el(root, EXT, "UBLExtensions")
        ext = _el(exts, EXT, "UBLExtension")
        _el(ext, EXT, "ExtensionURI", "urn:oasis:names:specification:ubl:dsig:enveloped:xades")
        _el(ext, EXT, "ExtensionContent")

    # --- Header (UBL sequence: CustomizationID, ProfileID, ID, UUID, IssueDate,
    #     IssueTime, InvoiceTypeCode, Note, DocumentCurrencyCode, TaxCurrencyCode) ---
    if prof.get("customization_id"):
        _el(root, CBC, "CustomizationID", prof["customization_id"])
    _el(root, CBC, "ProfileID", prof.get("profile_id", "reporting:1.0"))
    _el(root, CBC, "ID", canonical["name"])
    _el(root, CBC, "UUID", canonical.get("uuid") or str(uuid.uuid4()))
    _el(root, CBC, "IssueDate", canonical["issue_date"])
    if is_zatca:
        _el(root, CBC, "IssueTime", canonical.get("issue_time") or "00:00:00")
    # ZATCA: 388 tax invoice / 381 credit note, with the 7-digit transaction code
    # in @name (01 standard B2B, 02 simplified B2C). Peppol profiles: 380 / 381.
    if is_credit:
        type_code = "381"
    else:
        type_code = prof.get("type_code", "380")
    itc = _el(root, CBC, "InvoiceTypeCode", type_code)
    if is_zatca:
        simplified = canonical["partner"].get("type") == "person"
        itc.set("name", canonical.get("transaction_code") or ("0200000" if simplified else "0100000"))
    if is_credit and canonical.get("reason"):
        _el(root, CBC, "Note", canonical["reason"])
    _el(root, CBC, "DocumentCurrencyCode", canonical["currency"])
    if prof.get("tax_currency"):
        _el(root, CBC, "TaxCurrencyCode", prof["tax_currency"])
    # ZATCA standard invoices require a supply date: InvoicePeriod carrying the
    # delivery date (defaults to the issue date when not supplied).
    if is_zatca and not is_credit:
        period = _el(root, CAC, "InvoicePeriod")
        supply = canonical.get("delivery_date") or canonical["issue_date"]
        _el(period, CBC, "StartDate", supply)
        _el(period, CBC, "EndDate", supply)
    if canonical.get("purchase_order"):
        _el(root, CBC, "OrderReference", canonical["purchase_order"])
    # Credit/debit notes reference the original invoice (BR-KSA-56 for ZATCA;
    # BG-3 BillingReference in EN 16931 for the other profiles).
    if is_credit and (canonical.get("original_invoice") or is_zatca):
        bref = _el(root, CAC, "BillingReference")
        idr = _el(bref, CAC, "InvoiceDocumentReference")
        _el(idr, CBC, "ID", canonical.get("original_invoice") or "")
        if canonical.get("original_uuid"):
            _el(idr, CBC, "UUID", canonical["original_uuid"])

    # --- ZATCA chain inputs: ICV + PIH + QR reference (before the parties) ---
    if is_zatca:
        icv = _el(root, CAC, "AdditionalDocumentReference")
        _el(icv, CBC, "ID", "ICV")
        _el(icv, CBC, "UUID", str(canonical.get("icv") or 1))
        pih = _el(root, CAC, "AdditionalDocumentReference")
        _el(pih, CBC, "ID", "PIH")
        att = _el(pih, CAC, "Attachment")
        _el(att, CBC, "EmbeddedDocumentBinaryObject", canonical.get("pih") or ZATCA_DEFAULT_PIH, mimeCode="text/plain")
        # QR is completed by Orchida after hashing/signing (TLV base64); the
        # reference is present so the signed document carries the KSA-14 slot.
        qr = _el(root, CAC, "AdditionalDocumentReference")
        _el(qr, CBC, "ID", "QR")
        qatt = _el(qr, CAC, "Attachment")
        _el(qatt, CBC, "EmbeddedDocumentBinaryObject", canonical.get("qr_tlv", ""), mimeCode="text/plain")

    # --- Supplier ---
    supplier = _el(root, CAC, "AccountingSupplierParty")
    party = _el(supplier, CAC, "Party")
    if prof.get("endpoint_scheme"):
        # PINT AE participant electronic address: scheme 0235 + 10-digit TIN.
        tin = (company.tax_registration_number or "")[:10]
        _el(party, CBC, "EndpointID", tin, schemeID=prof["endpoint_scheme"])
    pid = _el(party, CAC, "PartyIdentification")
    _el(pid, CBC, "ID", company.tax_registration_number, schemeID=prof.get("party_scheme", "TIN"))
    pname = _el(party, CAC, "PartyName")
    _el(pname, CBC, "Name", company.legal_name or company.name)
    _postal(_el(party, CAC, "PostalAddress"), company.country_code,
            street=company.street or "", building=company.building_number or "",
            plot=company.plot_identification or "", district=company.district or "",
            city=company.city or "", region=company.region or "",
            postal_code=company.postal_code or "", national=is_zatca)
    ptx = _el(party, CAC, "PartyTaxScheme")
    _el(ptx, CBC, "CompanyID", company.tax_registration_number)
    ts = _el(ptx, CAC, "TaxScheme")
    _el(ts, CBC, "ID", "VAT")
    ple = _el(party, CAC, "PartyLegalEntity")
    _el(ple, CBC, "RegistrationName", company.legal_name or company.name)

    # --- Customer ---
    customer = _el(root, CAC, "AccountingCustomerParty")
    cparty = _el(customer, CAC, "Party")
    if prof.get("endpoint_scheme"):
        btin = (canonical["partner"].get("vat") or "")[:10]
        if btin:
            _el(cparty, CBC, "EndpointID", btin, schemeID=prof["endpoint_scheme"])
    cp_id = _el(cparty, CAC, "PartyIdentification")
    _el(cp_id, CBC, "ID", canonical["partner"].get("vat") or "N/A", schemeID=prof.get("party_scheme", "TIN"))
    cpn = _el(cparty, CAC, "PartyName")
    _el(cpn, CBC, "Name", canonical["partner"]["name"])
    p = canonical["partner"]
    # ZATCA standard (B2B) invoices require the buyer's national address too;
    # simplified B2C invoices may omit it (BR-KSA-10 conditional).
    buyer_national = is_zatca and p.get("type") != "person"
    _postal(_el(cparty, CAC, "PostalAddress"), p.get("country", company.country_code),
            street=p.get("street") or p.get("address", ""), building=p.get("building_number", ""),
            district=p.get("district", ""), city=p.get("city", ""), region=p.get("region", ""),
            postal_code=p.get("postal_code", ""), national=buyer_national)
    if p.get("vat"):
        cptx = _el(cparty, CAC, "PartyTaxScheme")
        _el(cptx, CBC, "CompanyID", p["vat"])
        cts = _el(cptx, CAC, "TaxScheme")
        _el(cts, CBC, "ID", "VAT")
    cple = _el(cparty, CAC, "PartyLegalEntity")
    _el(cple, CBC, "RegistrationName", p["name"])

    # --- Payment ---
    pm = _el(root, CAC, "PaymentMeans")
    if is_zatca and is_credit:
        # ZATCA: credit/debit notes use payment means code 10 and must carry the
        # issuance reason (KSA-10 / BR-KSA-17) in InstructionNote.
        _el(pm, CBC, "PaymentMeansCode", "10")
        _el(pm, CBC, "InstructionNote",
            canonical.get("reason") or "تعديل أو إلغاء التوريد (المادة 40 من اللائحة)")
    else:
        _el(pm, CBC, "PaymentMeansCode", mapped_payment)
    if canonical.get("due_date"):
        _el(pm, CBC, "PaymentDueDate", canonical["due_date"])

    # --- Tax total ---
    tax_total = _el(root, CAC, "TaxTotal")
    _el(tax_total, CBC, "TaxAmount", f"{canonical['amount_tax']:.2f}", currencyID=canonical["currency"])
    # A single UBL category can have multiple rates (e.g. Morocco S at
    # 20% and 10%); aggregating by category alone misstates the breakdown.
    by_code: dict[tuple[str, float], dict] = {}
    for ml in mapped_lines:
        key = (ml["tax_code"], ml["tax_rate"])
        agg = by_code.setdefault(key, {"base": 0.0, "tax": 0.0, "rate": ml["tax_rate"]})
        agg["base"] += ml["net"]
        agg["tax"] += ml["tax_amount"]
    for (code, _rate), agg in by_code.items():
        sub = _el(tax_total, CAC, "TaxSubtotal")
        _el(sub, CBC, "TaxableAmount", f"{agg['base']:.2f}", currencyID=canonical["currency"])
        _el(sub, CBC, "TaxAmount", f"{agg['tax']:.2f}", currencyID=canonical["currency"])
        cat = _el(sub, CAC, "TaxCategory")
        _el(cat, CBC, "ID", code)
        _el(cat, CBC, "Percent", f"{agg['rate']:.2f}")
        scheme = _el(cat, CAC, "TaxScheme")
        _el(scheme, CBC, "ID", "VAT")

    # --- Monetary totals ---
    lmt = _el(root, CAC, "LegalMonetaryTotal")
    _el(lmt, CBC, "LineExtensionAmount", f"{canonical['amount_untaxed']:.2f}", currencyID=canonical["currency"])
    _el(lmt, CBC, "TaxExclusiveAmount", f"{canonical['amount_untaxed']:.2f}", currencyID=canonical["currency"])
    _el(lmt, CBC, "TaxInclusiveAmount", f"{canonical['amount_total']:.2f}", currencyID=canonical["currency"])
    _el(lmt, CBC, "PayableAmount", f"{canonical['amount_total']:.2f}", currencyID=canonical["currency"])

    # --- Lines (UBL sequence: ID, quantity, LineExtensionAmount,
    #     AllowanceCharge, TaxTotal, Item, Price) ---
    for i, ml in enumerate(mapped_lines, start=1):
        line = _el(root, CAC, line_tag)
        _el(line, CBC, "ID", str(i))
        _el(line, CBC, qty_tag, f"{ml['quantity']:g}", unitCode=ml["uom_code"])
        _el(line, CBC, "LineExtensionAmount", f"{ml['net']:.2f}", currencyID=canonical["currency"])
        if ml.get("discount_pct"):
            allowance = _el(line, CAC, "AllowanceCharge")
            _el(allowance, CBC, "ChargeIndicator", "false")
            _el(allowance, CBC, "MultiplierFactorNumeric", f"{ml['discount_pct']:g}")
            _el(allowance, CBC, "Amount", f"{ml['discount_amount']:.2f}", currencyID=canonical["currency"])
            # EN 16931: a line allowance percentage requires its base amount.
            _el(allowance, CBC, "BaseAmount", f"{ml['quantity'] * ml['unit_price']:.2f}",
                currencyID=canonical["currency"])
        if is_zatca:
            # ZATCA requires a TaxTotal per invoice line (standard & simplified).
            ltt = _el(line, CAC, "TaxTotal")
            _el(ltt, CBC, "TaxAmount", f"{ml['tax_amount']:.2f}", currencyID=canonical["currency"])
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

    ET.register_namespace("", default_ns)
    ET.register_namespace("cbc", CBC)
    ET.register_namespace("cac", CAC)
    ET.register_namespace("ext", EXT)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")
