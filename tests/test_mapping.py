from connector import mapping
from connector.models import MappingRule
from sqlalchemy import select


def test_defaults_seeded(env, company):
    with env.sessions() as s:
        assert mapping.resolve(s, company["id"], "uom", "Units") == "EA"
        assert mapping.resolve(s, company["id"], "uom", "kg") == "KGM"
        assert mapping.resolve(s, company["id"], "tax", "standard_vat") == "T1"
        assert mapping.resolve(s, company["id"], "payment", "cash") == "1"
        assert mapping.resolve(s, company["id"], "uom", "NoSuchUnit") is None


def test_ae_codes(env, company_ae):
    with env.sessions() as s:
        assert mapping.resolve(s, company_ae["id"], "tax", "standard_vat") == "S"
        assert mapping.tax_rate("AE", "standard_vat") == 5.0
        assert mapping.tax_rate("EG", "standard_vat") == 14.0
        assert mapping.tax_rate("SA", "standard_vat") == 15.0


def test_custom_override_and_reverse(env, company):
    with env.sessions() as s:
        rule = s.scalar(select(MappingRule).where(
            MappingRule.company_id == company["id"], MappingRule.kind == "uom", MappingRule.source == "Units"))
        rule.target = "H87"  # piece — company-specific customization
        s.commit()
    with env.sessions() as s:
        assert mapping.resolve(s, company["id"], "uom", "Units") == "H87"
        assert mapping.reverse_resolve(s, company["id"], "uom", "H87") == "Units"


def test_seed_idempotent(env, company):
    with env.sessions() as s:
        before = len(s.scalars(select(MappingRule).where(MappingRule.company_id == company["id"])).all())
        mapping.seed_defaults(s, company["id"], "EG")
        s.commit()
    with env.sessions() as s:
        after = len(s.scalars(select(MappingRule).where(MappingRule.company_id == company["id"])).all())
    assert before == after
