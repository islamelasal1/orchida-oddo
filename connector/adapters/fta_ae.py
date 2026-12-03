"""UAE — FTA e-invoicing (Peppol PINT AE, UBL 2.1 XML)."""
from .base import PlatformAdapter, register
from ._ubl_common import ubl_transform

register(
    PlatformAdapter(
        key="fta_ae",
        country="AE",
        authority="FTA",
        name_ar="الهيئة الاتحادية للضرائب — الإمارات",
        name_en="UAE Federal Tax Authority — PINT AE",
        format="ubl_xml",
        currency="AED",
        transform=ubl_transform("AE"),
        extra_rules=["pint_ae", "trn_format"],
    )
)
