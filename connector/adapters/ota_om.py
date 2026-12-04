"""Oman — OTA Fawtara e-invoicing (UBL 2.1 XML, PINT OM).

Decision 189/2026: five-corner ASP model, XML mandatory, QR on simplified
(B2C) invoices, issuance within 15 days of supply, 10-year retention.
Phases: Apr 2027 (> OMR 5M turnover), Oct 2027 (all). The ASP performs the
clearance/reporting; the connector emits the PINT OM-shaped UBL.
"""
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
        extra_rules=["om_vat_format", "pint_om_profile", "issue_within_15_days",
                     "qr_for_simplified", "asp_five_corner"],
    )
)
