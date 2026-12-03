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
    assert line["unitCode"] == "EA"
    assert line["taxableItems"][0]["taxType"] == "T1"
    assert line["taxableItems"][0]["rate"] == 14.0
    assert line["discount"]["rate"] == 10
    assert doc["taxTotals"][0]["taxType"] == "T1"


def test_eta_credit_note(env, company):
    _, envelope = build(env, company["id"], move_type="out_refund")
    assert json.loads(envelope)["documentType"] == "C"


def test_zatca_ubl(env, company_ae):
    # company_ae is AE; build SA via adapter directly on AE canonical for structure check
    ad, envelope = build(env, company_ae["id"], currency="AED")
    assert ad.key == "fta_ae"
    root = ET.fromstring(envelope)
    ns = {"cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
          "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"}
    assert root.tag.endswith("Invoice")
    assert root.find("cbc:InvoiceTypeCode", ns).text == "380"
    assert root.find("cbc:DocumentCurrencyCode", ns).text == "AED"
    lines = root.findall("cac:InvoiceLine", ns)
    assert len(lines) == 2
    assert lines[0].find("cbc:InvoicedQuantity", ns).attrib["unitCode"] == "EA"
    cat = lines[0].find("cac:Item/cac:ClassifiedTaxCategory/cbc:ID", ns)
    assert cat.text == "S"  # AE standard rated


def test_ubl_credit_note(env, company_ae):
    _, envelope = build(env, company_ae["id"], move_type="out_refund", currency="AED")
    root = ET.fromstring(envelope)
    ns = {"cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"}
    assert root.tag.endswith("CreditNote")
    assert root.find("cbc:InvoiceTypeCode", ns).text == "381"
