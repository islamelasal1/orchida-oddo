"""Runtime app settings — the default country the whole program opens on.

Egypt (EG) is the default. The dashboard Settings screen can switch the default
country at runtime; the choice is persisted in the `app_settings` table and
survives restarts. The env `ORCHIDA_DEFAULT_COUNTRY` only seeds the initial value.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from . import adapters
from .models import AppSetting

DEFAULT_COUNTRY_KEY = "default_country"


def supported_countries() -> list[str]:
    return [a.country for a in adapters.all_adapters()]


def get_default_country(session: Session, settings) -> str:
    row = session.get(AppSetting, DEFAULT_COUNTRY_KEY)
    if row and row.value:
        return row.value
    return getattr(settings, "default_country", "EG") or "EG"


def set_default_country(session: Session, country: str) -> str:
    country = (country or "").strip().upper()
    if country not in supported_countries():
        raise ValueError(f"Unsupported country '{country}'. Supported: {', '.join(supported_countries())}")
    row = session.get(AppSetting, DEFAULT_COUNTRY_KEY)
    if row is None:
        row = AppSetting(key=DEFAULT_COUNTRY_KEY, value=country)
        session.add(row)
    else:
        row.value = country
    session.flush()
    return country


def seed_default_country(session: Session, settings) -> str:
    """Idempotently seed the default country on startup (Egypt unless overridden)."""
    row = session.get(AppSetting, DEFAULT_COUNTRY_KEY)
    if row is None:
        country = (getattr(settings, "default_country", "EG") or "EG").strip().upper()
        if country not in supported_countries():
            country = "EG"
        session.add(AppSetting(key=DEFAULT_COUNTRY_KEY, value=country))
        session.flush()
        return country
    return row.value


def default_company_id(session: Session, settings) -> int | None:
    """The company the dashboard opens on: first company of the default country."""
    from .models import Company

    country = get_default_country(session, settings)
    company = session.scalar(
        select_company_by_country(country)
    )
    return company.id if company else None


def select_company_by_country(country: str):
    from sqlalchemy import select

    from .models import Company

    return select(Company).where(Company.country_code == country).order_by(Company.id).limit(1)
