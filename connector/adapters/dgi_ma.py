"""Morocco — DGI e-invoicing (UBL 2.1 XML)."""
from .base import PlatformAdapter, register
from ._ubl_common import ubl_transform

register(
    PlatformAdapter(
        key="dgi_ma",
        country="MA",
        authority="DGI",
        name_ar="المديرية العامة للضرائب — المغرب",
        name_en="Direction Générale des Impôts — Morocco",
        format="ubl_xml",
        currency="MAD",
        transform=ubl_transform("MA"),
        extra_rules=["ice_format"],
    )
)
