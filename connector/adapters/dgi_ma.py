"""Morocco — DGI e-invoicing (UBL 2.1 XML, EN 16931 base).

Art. 145-IX CGI: ICE (15 digits) mandatory for both parties on B2B invoices,
clearance model via the DGI platform, 10-year retention (Art. 211 CGI). The
implementing decree is not yet published, so the national profile details are
guidance-only; the ICE Mod-97 check key is advisory (pre-2011 ICEs are valid
without it). UNCL5305 tax categories and UNCL4461 payment means are used.
"""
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
        extra_rules=["ice_format", "ice_both_parties", "ice_checksum_advisory", "retention_10_years"],
    )
)
