"""Adapter contract + registry."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

_REGISTRY: dict[str, "PlatformAdapter"] = {}
_BY_COUNTRY: dict[str, str] = {}


@dataclass
class PlatformAdapter:
    key: str
    country: str
    authority: str  # e.g. ETA
    name_ar: str
    name_en: str
    format: str  # json / ubl_xml
    currency: str
    transform: Callable[[dict, object], str]  # (canonical, company) -> serialized envelope
    extra_rules: list[str] = field(default_factory=list)


def register(adapter: PlatformAdapter) -> PlatformAdapter:
    _REGISTRY[adapter.key] = adapter
    _BY_COUNTRY[adapter.country] = adapter.key
    return adapter


def get(key: str) -> PlatformAdapter:
    if key not in _REGISTRY:
        raise KeyError(f"Unknown adapter '{key}'. Registered: {sorted(_REGISTRY)}")
    return _REGISTRY[key]


def get_for_country(country: str) -> PlatformAdapter:
    return get(_BY_COUNTRY.get(country, "eta_eg"))


def all_adapters() -> list[PlatformAdapter]:
    return list(_REGISTRY.values())
