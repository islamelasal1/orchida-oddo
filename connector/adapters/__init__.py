"""Adapter framework registry.

Spec: "Adapter Framework" — route invoices to multiple international tax
platforms without touching the core code. Adding a country = adding one module
that registers an adapter; nothing else changes.
"""
from __future__ import annotations

from .base import PlatformAdapter, register, get, get_for_country, all_adapters

# Import side-effect: each module registers its adapter.
from . import eta_eg, zatca_sa, fta_ae, dgi_ma, ota_om  # noqa: F401,E402

__all__ = ["PlatformAdapter", "register", "get", "get_for_country", "all_adapters"]
