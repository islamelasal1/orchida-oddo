import json
import xml.etree.ElementTree as ET

from connector import adapters
from connector.models import Company
from connector.orchestrator import attach_mapped_codes, normalize
from conftest import invoice_payload


def test_registry_has_five_authorities():
    keys = {a.key for a in adapters.all_adapters()}
    assert keys == {"eta_eg", "zatca_sa", "fta_ae", "dgi_ma", "ota_om"}
    assert adapters.get_for_country("EG").authority == "ETA"
    assert adapters.get_for_country("SA").authority == "ZATCA"
    assert adapters.get_for_country("AE").format == "ubl_xml"


def build(env, company_id, **kw):
    with env.sessions() as s:
        c = s.get(Company, company_id)
        canon, _ = normalize(c, invoice_payload(**kw))
        canon = attach_mapped_codes(s, c, canon)
        ad = adapters.get(c.adapter_key)
        return ad, ad.transform(canon, c)


def test_eta_json_envelope(env, company):
    ad, envelope = build(env, company["id"])
    doc = json.loads(envelope)
    assert ad.format == "json"
    assert doc["issuer"]["id"] == "300125478912"
    assert doc["documentType"] == "I"
    assert doc["receiver"]["type"] == "B"
    assert len(doc["invoiceLines"]) == 2
    line = doc["invoiceLines"][0]
    assert line["unitType"] == "EA"  # ETA field is unitType, not unitCode
    assert "unitCode" not in line
    assert line["taxableItems"][0]["taxType"] == "T1"
    assert line["taxableItems"][0]["subType"] == "V009"  # standard rate, not V001 (export)
    assert line["taxableItems"][0]["rate"] == 14.0
    assert line["discount"]["rate"] == 10
    assert doc["taxTotals"][0]["taxType"] == "T1"
    # issuer.address is a structure carrying branchID + country (ETA schema)
    assert doc["issuer"]["address"]["branchID"] == "0"
    assert doc["issuer"]["address"]["country"] == "EG"
    assert doc["receiver"]["address"]["country"] == "EG"
    # totalSalesAmount is gross (before discount); netAmount = gross - discount.
    assert doc["totalSalesAmount"] == 3000.0   # 2*1000 + 5*200
    assert doc["totalDiscountAmount"] == 200.0  # 10% of 2000
    assert doc["netAmount"] == 2800.0
    assert doc["payment"]["terms"]  # official field name is "terms"


def test_eta_credit_note(env, company):
    _, envelope = build(env, company["id"], move_type="out_refund")
    assert json.loads(envelope)["documentType"] == "C"


NS = {"cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
      "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"}


def test_fta_ae_ubl(env, company_ae):
    ad, envelope = build(env, company_ae["id"], currency="AED")
    assert ad.key == "fta_ae"
    root = ET.fromstring(envelope)
    assert root.tag.endswith("Invoice")
    assert root.find("cbc:InvoiceTypeCode", NS).text == "380"  # Peppol BIS invoice
    assert root.find("cbc:DocumentCurrencyCode", NS).text == "AED"
    lines = root.findall("cac:InvoiceLine", NS)
    assert len(lines) == 2
    assert lines[0].find("cbc:InvoicedQuantity", NS).attrib["unitCode"] == "EA"
    cat = lines[0].find("cac:Item/cac:ClassifiedTaxCategory/cbc:ID", NS)
    assert cat.text == "S"  # AE standard rated


def test_pint_ae_profile(env, company_ae):
    _, envelope = build(env, company_ae["id"], currency="AED")
    root = ET.fromstring(envelope)
    # PINT AE specification + business process identifiers (BR-AE-01/02).
    assert root.find("cbc:CustomizationID", NS).text == "urn:peppol:pint:billing-1@ae-1"
    assert root.find("cbc:ProfileID", NS).text == "urn:peppol:bis:billing"
    assert root.find("cbc:UUID", NS) is not None
    assert root.find("cbc:TaxCurrencyCode", NS).text == "AED"
    # Seller electronic address uses scheme 0235 + first 10 digits of the TRN.
    ep = root.find("cac:AccountingSupplierParty/cac:Party/cbc:EndpointID", NS)
    assert ep.attrib["schemeID"] == "0235" and ep.text == "1002345678"


def test_zatca_phase2_structure(env, company_sa):
    ad, envelope = build(env, company_sa["id"], currency="SAR")
    assert ad.key == "zatca_sa"
    root = ET.fromstring(envelope)
    # ZATCA uses 388 (tax invoice) with the 7-digit transaction code in @name.
    itc = root.find("cbc:InvoiceTypeCode", NS)
    assert itc.text == "388" and itc.attrib["name"] == "0100000"  # standard B2B
    assert root.find("cbc:ProfileID", NS).text == "reporting:1.0"
    assert root.find("cbc:UUID", NS) is not None
    assert root.find("cbc:IssueTime", NS) is not None
    refs = {r.find("cbc:ID", NS).text: r for r in root.findall("cac:AdditionalDocumentReference", NS)}
    assert "ICV" in refs and "PIH" in refs and "QR" in refs
    # Genesis PIH is the ZATCA BR-KSA-26 constant (base64 of hex SHA-256 of "0").
    pih = refs["PIH"].find("cac:Attachment/cbc:EmbeddedDocumentBinaryObject", NS)
    assert pih.text.startswith("NWZlY2ViNjZmZmM4") and pih.attrib["mimeCode"] == "text/plain"
    assert refs["ICV"].find("cbc:UUID", NS).text == "1"


def test_zatca_simplified_b2c(env, company_sa):
    # A person buyer → simplified invoice transaction code 0200000.
    ad, envelope = build(env, company_sa["id"], currency="SAR",
                         partner={"name": "فرد", "type": "person", "vat": "", "country": "SA"})
    root = ET.fromstring(envelope)
    assert root.find("cbc:InvoiceTypeCode", NS).attrib["name"] == "0200000"


def test_morocco_ice_party_identifier(env, company_ma):
    ad, envelope = build(env, company_ma["id"], currency="MAD")
    assert ad.key == "dgi_ma"
    root = ET.fromstring(envelope)
    pid = root.find("cac:AccountingSupplierParty/cac:Party/cac:PartyIdentification/cbc:ID", NS)
    assert pid.attrib["schemeID"] == "ICE"  # Morocco uses the ICE identifier


def test_ubl_credit_note(env, company_ae):
    _, envelope = build(env, company_ae["id"], move_type="out_refund", currency="AED")
    root = ET.fromstring(envelope)
    ns = {"cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"}
    assert root.tag.endswith("CreditNote")
    assert root.find("cbc:InvoiceTypeCode", ns).text == "381"


def test_zatca_credit_note_kasa10(env, company_sa):
    # BR-KSA-56 BillingReference + KSA-10 InstructionNote + payment means 10.
    _, envelope = build(env, company_sa["id"], move_type="out_refund", currency="SAR",
                        original_invoice="INV/2026/00042",
                        original_uuid="11111111-2222-3333-4444-555555555555",
                        reason="Goods returned after supply")
    root = ET.fromstring(envelope)
    assert root.tag.endswith("CreditNote")
    assert root.find("cbc:InvoiceTypeCode", NS).text == "381"
    idr = root.find("cac:BillingReference/cac:InvoiceDocumentReference", NS)
    assert idr.find("cbc:ID", NS).text == "INV/2026/00042"
    assert idr.find("cbc:UUID", NS).text == "11111111-2222-3333-4444-555555555555"
    pm = root.find("cac:PaymentMeans", NS)
    assert pm.find("cbc:PaymentMeansCode", NS).text == "10"
    assert pm.find("cbc:InstructionNote", NS).text == "Goods returned after supply"


def test_zatca_extensions_national_address_line_tax(env, company_sa):
    _, envelope = build(env, company_sa["id"], currency="SAR")
    root = ET.fromstring(envelope)
    ext_ns = {"ext": "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2"}
    uri = root.find("ext:UBLExtensions/ext:UBLExtension/ext:ExtensionURI", ext_ns)
    assert uri is not None and uri.text == "urn:oasis:names:specification:ubl:dsig:enveloped:xades"
    # Seller national address (KSA-3): building, plot, district, postal zone.
    addr = root.find("cac:AccountingSupplierParty/cac:Party/cac:PostalAddress", NS)
    assert addr.find("cbc:BuildingNumber", NS).text == "2322"
    assert addr.find("cbc:PlotIdentification", NS).text == "2322"
    assert addr.find("cbc:CitySubdivisionName", NS).text == "Olaya"
    assert addr.find("cbc:PostalZone", NS).text == "12333"
    # Supply date (InvoicePeriod) + per-line TaxTotal are ZATCA requirements.
    assert root.find("cac:InvoicePeriod/cbc:StartDate", NS) is not None
    line = root.find("cac:InvoiceLine", NS)
    assert line.find("cac:TaxTotal/cbc:TaxAmount", NS) is not None
    # UBL 2.1 line sequence: AllowanceCharge before Item before Price; the
    # allowance percentage carries its BaseAmount (EN 16931).
    tags = [c.tag.split("}")[1] for c in line]
    assert tags.index("AllowanceCharge") < tags.index("Item") < tags.index("Price")
    assert line.find("cac:AllowanceCharge/cbc:BaseAmount", NS).text == "2000.00"


def test_eta_foreign_currency_and_items_discount(env, company):
    _, envelope = build(env, company["id"], currency="USD", currency_exchange_rate=48.5)
    doc = json.loads(envelope)
    uv = doc["invoiceLines"][0]["unitValue"]
    assert uv["currencySold"] == "USD" and uv["amountSold"] == 1000.0
    assert uv["currencyExchangeRate"] == 48.5 and uv["amountEGP"] == 48500.0
    # totalItemsDiscountAmount = sum of line itemsDiscount (ETA v1.0).
    assert doc["totalItemsDiscountAmount"] == 200.0
    assert doc["totalDiscountAmount"] == 200.0


def test_morocco_uncl_codes(env, company_ma):
    _, envelope = build(env, company_ma["id"], currency="MAD")
    root = ET.fromstring(envelope)
    # UNCL4461 payment means (credit=30) and UNCL5305 tax category (S), not the
    # legacy local TVA20 / 01-05 labels.
    assert root.find("cac:PaymentMeans/cbc:PaymentMeansCode", NS).text == "30"
    cat = root.find("cac:InvoiceLine/cac:Item/cac:ClassifiedTaxCategory/cbc:ID", NS)
    assert cat.text == "S"
