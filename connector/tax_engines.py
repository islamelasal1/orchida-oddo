"""Live tax-calculation engines (roadmap item — now implemented).

Each authority requires precise, reproducible tax outputs. The engine
recomputes the full breakdown (per line, per tax code, grand totals) from the
canonical document — independently of the adapter serialization — and is used
for tax reports, the /tax/calculate preview API and submission cross-checks.

Mode:
* local  — deterministic computation from the authority's rate table (default,
           and the fallback when a remote engine is unreachable).
* remote — POST to the authority/Orchida engine endpoint (ORCHIDA_TAX_ENGINE_URL)
           when configured; falls back to local on failure (audited).
"""
from __future__ import annotations

import logging

import httpx

from . import mapping

log = logging.getLogger("orchida.tax_engine")

ENGINE_VERSION = "orchida-tax-engine/1.0"


def compute_local(company, canonical: dict) -> dict:
    country = company.country_code
    table = mapping.TAX_CODES.get(country, mapping.TAX_CODES["EG"])
    lines = []
    by_code: dict[str, dict] = {}
    net_total = tax_total = discount_total = 0.0
    for i, l in enumerate(canonical.get("lines", []), start=1):
        key = l.get("tax", "standard_vat")
        code, rate, label = table.get(key, ("?", 0.0, key))
        rate = mapping.line_rate(country, l)  # honor per-line rate override
        gross = round(l["quantity"] * l["unit_price"], 2)
        discount = round(gross * l.get("discount_pct", 0) / 100, 2)
        net = round(gross - discount, 2)
        tax = round(net * rate / 100, 2)
        lines.append({
            "line": i, "name": l.get("name", ""), "tax_key": key, "tax_code": code, "rate": rate,
            "gross": gross, "discount": discount, "net": net, "tax": tax, "total": round(net + tax, 2),
        })
        agg = by_code.setdefault(code, {"code": code, "label": label, "rate": rate, "base": 0.0, "tax": 0.0, "lines": 0})
        agg["base"] = round(agg["base"] + net, 2)
        agg["tax"] = round(agg["tax"] + tax, 2)
        agg["lines"] += 1
        net_total += net
        tax_total += tax
        discount_total += discount
    return {
        "engine": ENGINE_VERSION, "mode": "local", "authority": country,
        "currency": canonical.get("currency", company.currency),
        "doc_type": canonical.get("doc_type", "invoice"),
        "lines": lines,
        "totals_by_code": list(by_code.values()),
        "net_total": round(net_total, 2),
        "tax_total": round(tax_total, 2),
        "discount_total": round(discount_total, 2),
        "gross_total": round(net_total + tax_total, 2),
    }


def compute(ctx, company, canonical: dict) -> dict:
    url = getattr(ctx.settings, "tax_engine_url", "")
    if url:
        try:
            r = httpx.post(
                f"{url.rstrip('/')}/v1/calculate",
                json={"country": company.country_code, "document": canonical},
                timeout=15,
            )
            if r.status_code == 200:
                data = r.json()
                data.setdefault("engine", ENGINE_VERSION)
                data["mode"] = "remote"
                return data
            log.warning("Remote tax engine HTTP %s — falling back to local", r.status_code)
        except httpx.HTTPError as e:
            log.warning("Remote tax engine unreachable (%s) — falling back to local", e)
    return compute_local(company, canonical)
