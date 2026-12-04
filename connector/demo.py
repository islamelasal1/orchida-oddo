"""Demo mode — seed companies, mappings, partners; generate realistic traffic.

Runs entirely against the in-process simulators (SimulatedOrchida +
SimulatedOdoo) so the full bi-directional pipeline can be demonstrated without
external systems. Disable with ORCHIDA_DEMO=0 for production.
"""
from __future__ import annotations

import logging
import random
import secrets
import threading
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import adapters, audit, mapping
from .models import ApiKey, Company, Document, MockOdooMove, PartnerProfile
from .security import encrypt_text, generate_api_key, generate_signing_keypair, hash_key

log = logging.getLogger("orchida.demo")

COMPANIES = [
    {
        "code": "ORCH-EG", "name": "أوركيديا للتجارة والتوزيع", "legal_name": "Orchida Trading & Distribution S.A.E",
        "country_code": "EG", "tax_registration_number": "300125478912", "currency": "EGP",
        "activity_code": "4620", "branch": "0", "cert_days": 220,
        "street": "شارع التسعين الشمالي", "building_number": "125", "district": "التجمع الخامس",
        "city": "القاهرة الجديدة", "region": "القاهرة", "postal_code": "11835",
        "alert_email": "finance@orchida-eg.example", "alert_phone": "+201001234567",
    },
    {
        "code": "ORCH-AE", "name": "Orchida Trading FZ-LLC — Dubai", "legal_name": "Orchida Trading FZ-LLC",
        "country_code": "AE", "tax_registration_number": "100234567800003", "currency": "AED",
        "activity_code": "5190", "branch": "0", "cert_days": 21,  # expiring soon -> dashboard alert
        "street": "Sheikh Zayed Road", "building_number": "42", "district": "DIFC",
        "city": "Dubai", "region": "Dubai", "postal_code": "00000",
        "alert_email": "tax@orchida-ae.example", "alert_phone": "+971501234567",
    },
    {
        "code": "ORCH-SA", "name": "شركة أوركيديا الرياض", "legal_name": "Orchida Riyadh Co.",
        "country_code": "SA", "tax_registration_number": "310123456700003", "currency": "SAR",
        "activity_code": "4711", "branch": "0", "cert_days": 320,
        # ZATCA national address: 4-digit building, 4-digit plot, 5-digit postal.
        "street": "طريق الملك فهد", "building_number": "2322", "district": "العليا",
        "city": "الرياض", "region": "منطقة الرياض", "postal_code": "12333",
        "plot_identification": "2322",
        "alert_email": "vat@orchida-sa.example", "alert_phone": "+966501234567",
    },
]

PARTNERS = {
    "EG": [
        {"odoo_id": 11, "name": "شركة النيل للتوريدات", "vat": "455128901", "type": "business", "address": "القاهرة — مصر الجديدة"},
        {"odoo_id": 12, "name": "مجموعة الدلتا الطبية", "vat": "612345678", "type": "business", "address": "المنصورة — طلخا"},
        {"odoo_id": 13, "name": "فندق الواحة — شرم الشيخ", "vat": "733456129", "type": "business", "address": "شرم الشيخ"},
        {"odoo_id": 14, "name": "عميل تجزئة", "vat": "", "type": "person", "address": "الجيزة"},
    ],
    "AE": [
        {"odoo_id": 21, "name": "Gulf Hypermarket LLC", "vat": "100987654300003", "type": "business", "address": "Dubai — Deira"},
        {"odoo_id": 22, "name": "Emirates Tech Solutions", "vat": "100456789000003", "type": "business", "address": "Abu Dhabi — Al Maryah"},
        {"odoo_id": 23, "name": "Desert Star Hospitality", "vat": "100321654900003", "type": "business", "address": "Dubai — JBR"},
    ],
    "SA": [
        {"odoo_id": 31, "name": "شركة نجد للمقاولات", "vat": "300987654300003", "type": "business", "address": "الرياض — العليا",
         "street": "شارع العليا العام", "building_number": "1450", "district": "العليا", "city": "الرياض",
         "region": "منطقة الرياض", "postal_code": "12211"},
        {"odoo_id": 32, "name": "مؤسسة البحر الأحمر التجارية", "vat": "300456123700003", "type": "business", "address": "جدة — الروضة",
         "street": "شارع الأمير سلطان", "building_number": "3080", "district": "الروضة", "city": "جدة",
         "region": "منطقة مكة المكرمة", "postal_code": "23434"},
    ],
}

PRODUCTS = {
    "EG": [
        ("جهاز نقاط بيع Orchida POS-X", "EG-6223001234567", "Units", 18500, "standard_vat"),
        ("قارئ باركود لاسلكي", "EG-6223007654321", "Units", 2400, "standard_vat"),
        ("رول ورق حراري 80مم", "EG-6223009988776", "Box", 320, "standard_vat"),
        ("اشتراك دعم فني سنوي", "EG-6223005544332", "Units", 9000, "standard_vat"),
        ("كابلات شبكة CAT6 (متر)", "EG-6223001122334", "m", 45, "standard_vat"),
    ],
    "AE": [
        ("Orchida POS Terminal X1", "AE-8901234567890", "Units", 6900, "standard_vat"),
        ("Thermal Printer T80", "AE-8907654321098", "Units", 1450, "standard_vat"),
        ("Annual Cloud Subscription", "AE-8905544332211", "Units", 3600, "standard_vat"),
        ("Installation Service (hours)", "AE-8901122334455", "Hour(s)", 250, "standard_vat"),
    ],
    "SA": [
        ("جهاز كاشير ذكي Orchida", "SA-6281234567890", "Units", 7200, "standard_vat"),
        ("طابعة فواتير حرارية", "SA-6287654321098", "Units", 1150, "standard_vat"),
        ("باقة تكامل سنوية", "SA-6285544332211", "Units", 4200, "standard_vat"),
    ],
}

PAYMENTS = ["cash", "credit", "bank_transfer", "card"]


def provision_company(session: Session, spec: dict) -> tuple[Company, str]:
    country = spec["country_code"]
    adapter = adapters.get_for_country(country)
    priv, pub = generate_signing_keypair()
    company = Company(
        code=spec["code"], name=spec["name"], legal_name=spec.get("legal_name", spec["name"]),
        country_code=country, tax_registration_number=spec["tax_registration_number"],
        currency=spec.get("currency", adapter.currency), adapter_key=adapter.key,
        activity_code=spec.get("activity_code", "4620"), branch=spec.get("branch", "0"),
        street=spec.get("street", ""), building_number=spec.get("building_number", ""),
        district=spec.get("district", ""), city=spec.get("city", ""),
        region=spec.get("region", ""), postal_code=spec.get("postal_code", ""),
        plot_identification=spec.get("plot_identification", ""),
        signing_key_encrypted=priv, public_key_pem=pub,
        cert_expires_at=date.today() + timedelta(days=spec.get("cert_days", 365)),
        webhook_secret=encrypt_text(secrets.token_urlsafe(32)),
        orchida_client_id=f"client-{spec['code'].lower()}",
        orchida_client_secret_encrypted=encrypt_text(secrets.token_urlsafe(24)),
        validation_overrides=spec.get("validation_overrides"),
        alert_email=spec.get("alert_email", ""),
        alert_phone=spec.get("alert_phone", ""),
        notification_channels=spec.get("notification_channels"),
    )
    session.add(company)
    session.flush()
    mapping.seed_defaults(session, company.id, country)
    key = generate_api_key()
    session.add(ApiKey(company_id=company.id, role="integration", label=f"{company.code} integration",
                       key_hash=hash_key(key), prefix=key[:12]))
    session.flush()
    return company, key


def seed_demo(session: Session, ctx) -> dict:
    """Idempotent seed: 3 companies + partners + initial document history."""
    demo_keys: dict[str, str] = {}
    cert_alerts: list[tuple[int, int, str]] = []
    for spec in COMPANIES:
        existing = session.scalar(select(Company).where(Company.code == spec["code"]))
        if existing:
            # Backfill notification recipients for companies seeded before the
            # multi-channel feature existed (idempotent, demo only).
            if spec.get("alert_email") and not existing.alert_email:
                existing.alert_email = spec["alert_email"]
            if spec.get("alert_phone") and not existing.alert_phone:
                existing.alert_phone = spec["alert_phone"]
            continue
        company, key = provision_company(session, spec)
        demo_keys[company.code] = key
        for p in PARTNERS.get(spec["country_code"], []):
            session.add(PartnerProfile(
                company_id=company.id, odoo_partner_id=p["odoo_id"], name=p["name"], tax_id=p["vat"],
                country_code=spec["country_code"], buyer_type=p["type"], address=p["address"],
                issues=[] if p["vat"] else [{"code": "missing_tax_id", "message": "الرقم الضريبي غير مسجل"}],
            ))
        if spec.get("cert_days", 365) <= 30:
            cert_alerts.append((company.id, spec["cert_days"], company.name))
    session.commit()
    for cid, days, name in cert_alerts:
        ctx.orchida.push_alert(cid,
                               f"شهادة التوقيع الإلكتروني لشركة {name} تنتهي خلال {days} يوماً — يرجى التجديد",
                               f"Signing certificate for {name} expires in {days} days")

    # Initial history so the dashboard opens alive.
    if (session.scalar(select(func.count(Document.id))) or 0) == 0:
        companies = session.scalars(select(Company).order_by(Company.id)).all()
        plan = [("ok",)] * 7 + [("flaky",), ("rejected",), ("invalid",), ("outage",)]
        for (scenario,) in plan:
            company = random.choice(companies[:2]) if scenario in ("invalid", "rejected") else random.choice(companies)
            generate_invoice(session, ctx, company, scenario=scenario)
        session.commit()
        for company in companies[:2]:
            generate_inbound(ctx, company)
    drain = getattr(ctx.orchida, "drain_inline", None)
    if drain:
        drain()
    return demo_keys


def _next_odoo_id(session: Session, company_id: int) -> int:
    n = session.scalar(select(func.count(MockOdooMove.id)).where(MockOdooMove.company_id == company_id)) or 0
    return 1000 + n + 1


def generate_invoice(session: Session, ctx, company: Company, scenario: str = "ok", rng: random.Random | None = None) -> Document:
    from .orchestrator import create_outbound

    rng = rng or random
    partners = PARTNERS.get(company.country_code, PARTNERS["EG"])
    products = PRODUCTS.get(company.country_code, PRODUCTS["EG"])
    if scenario == "invalid":
        partner = next((p for p in partners if not p["vat"]), {**partners[0], "vat": ""})
    else:
        partner = rng.choice([p for p in partners if p["vat"]] or partners)
    is_credit = rng.random() < 0.15
    odoo_id = _next_odoo_id(session, company.id)
    seq = session.scalar(select(func.count(Document.id)).where(Document.company_id == company.id)) or 0
    prefix = "CRN" if is_credit else "INV"
    lines = []
    for prod in rng.sample(products, k=min(len(products), rng.randint(1, 3))):
        name, code, uom, price, tax = prod
        lines.append({
            "name": name, "product_code": code, "uom": uom,
            "quantity": rng.randint(1, 6), "unit_price": price,
            "discount_pct": rng.choice([0, 0, 0, 5, 10]), "tax": tax,
        })
    payload = {
        "odoo_id": odoo_id,
        "move_type": "out_refund" if is_credit else "out_invoice",
        "name": f"{prefix}/{date.today().year}/{seq + 1:05d}",
        "invoice_date": date.today().isoformat(),
        "due_date": (date.today() + timedelta(days=30)).isoformat(),
        "currency": company.currency,
        "payment_method": rng.choice(PAYMENTS),
        "partner": dict(partner),
        "lines": lines,
        "simulate": scenario,
    }
    if is_credit:
        # Credit notes carry the issuance reason (KSA-10) and the original
        # invoice reference (BR-KSA-56 / EN 16931 BillingReference).
        payload["reason"] = "رد سلع / تعديل التوريد بعد الإصدار"
        payload["original_invoice"] = f"INV/{date.today().year}/{max(seq, 1):05d}"
    # Occasional document-level fees (spec figure 1) so the feature is visible live.
    if not is_credit and scenario != "invalid" and rng.random() < 0.25:
        payload["fees"] = [rng.choice([
            {"name": "رسوم توصيل", "amount": 50.0},
            {"name": "رسوم خدمة", "amount": 25.0},
            {"name": "رسوم تغليف", "amount": 15.0, "tax": "zero"},
        ])]
    return create_outbound(session, ctx, company, payload, actor="odoo:demo")


def generate_batch(session: Session, ctx, company: Company, size: int = 10, rng: random.Random | None = None):
    """Month-end style batch: mostly valid, a few failures to exercise DLQ."""
    from .orchestrator import create_batch

    rng = rng or random
    payloads = []
    for i in range(size):
        scenario = rng.choices(["ok", "flaky", "rejected", "invalid"], weights=[80, 8, 7, 5])[0]
        partners = PARTNERS.get(company.country_code, PARTNERS["EG"])
        products = PRODUCTS.get(company.country_code, PRODUCTS["EG"])
        partner = next((p for p in partners if not p["vat"]), {**partners[0], "vat": ""}) if scenario == "invalid" \
            else rng.choice([p for p in partners if p["vat"]] or partners)
        odoo_id = 50000 + (session.scalar(select(func.count(MockOdooMove.id))) or 0) + i
        seq = (session.scalar(select(func.count(Document.id)).where(Document.company_id == company.id)) or 0) + i + 1
        lines = []
        for prod in rng.sample(products, k=min(len(products), rng.randint(1, 3))):
            name, code, uom, price, tax = prod
            lines.append({"name": name, "product_code": code, "uom": uom, "quantity": rng.randint(1, 6),
                          "unit_price": price, "discount_pct": rng.choice([0, 0, 5]), "tax": tax})
        payloads.append({
            "odoo_id": odoo_id, "move_type": "out_invoice",
            "name": f"INV/{date.today().year}/{seq:05d}",
            "invoice_date": date.today().isoformat(), "currency": company.currency,
            "payment_method": rng.choice(PAYMENTS), "partner": dict(partner), "lines": lines,
            "simulate": scenario,
        })
    return create_batch(session, ctx, company, payloads,
                        label=f"إغلاق الشهر — {date.today():%Y-%m}", actor="odoo:demo-batch")


def generate_inbound(ctx, company: Company, rng: random.Random | None = None) -> None:
    """Simulate a supplier invoice arriving from the Orchida platform."""
    rng = rng or random
    products = PRODUCTS.get(company.country_code, PRODUCTS["EG"])
    tax_code = mapping.TAX_CODES[company.country_code]["standard_vat"][0]
    rate = mapping.TAX_CODES[company.country_code]["standard_vat"][1]
    lines = []
    net = 0.0
    for prod in rng.sample(products, k=min(len(products), rng.randint(1, 3))):
        name, code, uom, price, _tax = prod
        qty = rng.randint(1, 5)
        uom_code = mapping.DEFAULT_UOM.get(uom, ("EA", ""))[0]
        lines.append({"name": name, "product_code": code, "uom_code": uom_code, "quantity": qty,
                      "unit_price": price, "discount_pct": 0, "tax_code": tax_code, "tax_rate": rate})
        net += qty * price
    tax_amount = round(net * rate / 100, 2)
    supplier = rng.choice([
        {"name": "Orchida Soft — خدمات المنصة", "vat": company.tax_registration_number},
        {"name": "المورد التقني الموحد", "vat": company.tax_registration_number},
    ])
    payload = {
        "name": f"SUP-{date.today().year}-{rng.randint(1000, 9999)}",
        "issue_date": date.today().isoformat(),
        "currency": company.currency,
        "payment_code": mapping.PAYMENT_CODES[company.country_code]["credit"][0],
        "partner": supplier,
        "lines": lines,
        "amount_untaxed": round(net, 2),
        "amount_tax": tax_amount,
        "amount_total": round(net + tax_amount, 2),
    }
    ctx.orchida.push_supplier_invoice(company.id, payload)
    drain = getattr(ctx.orchida, "drain_inline", None)
    if drain:
        drain()


class Autopilot:
    """Background traffic generator so the demo dashboard stays live."""

    def __init__(self, ctx, app_state, interval: float = 7.0):
        self.ctx = ctx
        self.state = app_state
        self.interval = interval
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True, name="autopilot")
        self._thread.start()

    def stop(self, timeout: float = 2.0):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=timeout)

    def _run(self):
        scenarios = ["ok"] * 78 + ["flaky"] * 8 + ["rejected"] * 6 + ["invalid"] * 6 + ["outage"] * 2
        while not self._stop.wait(self.interval):
            if not getattr(self.state, "autopilot_enabled", False):
                continue
            try:
                with self.ctx.sessions() as session:
                    companies = session.scalars(select(Company).order_by(Company.id)).all()
                    if not companies:
                        continue
                    weights = ([5, 3, 2] + [1] * len(companies))[: len(companies)]
                    company = random.choices(companies, weights=weights)[0]
                    if random.random() < 0.12:
                        generate_inbound(self.ctx, company)
                    else:
                        generate_invoice(session, self.ctx, company, scenario=random.choice(scenarios))
                        session.commit()
            except Exception:  # noqa: BLE001
                log.exception("Autopilot tick failed")
