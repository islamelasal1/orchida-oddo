"""Oman — OTA e-invoicing (UBL 2.1 XML)."""
from .base import PlatformAdapter, register
from ._ubl_common import ubl_transform

register(
    PlatformAdapter(
        key="ota_om",
        country="OM",
        authority="OTA",
        name_ar="جهاز الضرائب — عُمان",
        name_en="Oman Tax Authority",
        format="ubl_xml",
        currency="OMR",
        transform=ubl_transform("OM"),
        extra_rules=["om_vat_format"],
    )
)
