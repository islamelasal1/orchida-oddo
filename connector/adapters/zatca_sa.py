"""Saudi Arabia — ZATCA Fatoora (UBL 2.1 XML)."""
from .base import PlatformAdapter, register
from ._ubl_common import ubl_transform

register(
    PlatformAdapter(
        key="zatca_sa",
        country="SA",
        authority="ZATCA",
        name_ar="هيئة الزكاة والضريبة والجمارك — فاتورة",
        name_en="ZATCA Fatoora — KSA",
        format="ubl_xml",
        currency="SAR",
        transform=ubl_transform("SA"),
        extra_rules=["zatca_tin_format", "phase2_integration"],
    )
)
