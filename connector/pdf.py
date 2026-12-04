"""Human-readable PDF copy of an e-invoice (spec supported formats: PDF).

Renders a bilingual tax-invoice PDF with correct Arabic shaping (arabic_reshaper
+ python-bidi), the per-line tax breakdown, the authority status, the digital
signature fingerprint and a QR code carrying the key submission data — the
printable companion of the signed JSON/UBL archive.
"""
from __future__ import annotations

import io
import json
import logging
import os
import re
from datetime import datetime

logging.getLogger("fontTools").setLevel(logging.WARNING)  # subsetter is very chatty at INFO

import arabic_reshaper
import qrcode
from bidi.algorithm import get_display
from fpdf import FPDF
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import tax_engines
from .models import Archive, Company, Document
from .orchestrator import normalize

FONT_DIR = os.environ.get("ORCHIDA_PDF_FONT_DIR", "/usr/share/fonts/truetype/dejavu")


def _ar(text: str) -> str:
    """Shape + bidi-reorder Arabic for correct visual rendering in the PDF."""
    return get_display(arabic_reshaper.reshape(str(text)))


def _has_arabic(text: str) -> bool:
    return bool(re.search(r"[\u0600-\u06FF]", str(text)))


def _txt(text: str) -> str:
    text = str(text)
    return _ar(text) if _has_arabic(text) else text


class _InvoicePDF(FPDF):
    def __init__(self, company: Company, doc: Document):
        super().__init__(format="A4")
        self.company = company
        self.doc = doc
        self.set_auto_page_break(auto=True, margin=18)
        self.set_margins(14, 14, 14)
        regular = os.path.join(FONT_DIR, "DejaVuSans.ttf")
        bold = os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf")
        if not os.path.exists(regular):
            raise RuntimeError(f"Arabic-capable font not found at {regular}; set ORCHIDA_PDF_FONT_DIR")
        self.add_font("DejaVu", "", regular)
        self.add_font("DejaVu", "B", bold if os.path.exists(bold) else regular)

    def header(self):
        self.set_font("DejaVu", "B", 15)
        self.set_text_color(16, 90, 80)
        self.cell(0, 8, _txt(self.company.legal_name or self.company.name), align="R", new_x="LMARGIN", new_y="NEXT")
        self.set_font("DejaVu", "", 9)
        self.set_text_color(90, 100, 120)
        self.cell(0, 5, f"TIN: {self.company.tax_registration_number}  ·  {self.company.country_code}  ·  {self.company.currency}",
                  align="R", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)
        self.set_draw_color(200, 210, 225)
        self.line(14, self.get_y(), 196, self.get_y())
        self.ln(4)

    def footer(self):
        self.set_y(-16)
        self.set_font("DejaVu", "", 7.5)
        self.set_text_color(130, 140, 160)
        self.cell(0, 4, "Orchida Odoo Connector  ·  e-Invoice PDF copy  ·  " + datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
                  align="C", new_x="LMARGIN", new_y="NEXT")
        self.cell(0, 4, f"Page {self.page_no()}/{{nb}}", align="C")


def render_invoice_pdf(session: Session, company: Company, doc: Document) -> bytes:
    canonical, _ = normalize(company, doc.payload or {})
    breakdown = tax_engines.compute_local(company, canonical)
    archive = session.scalar(select(Archive).where(Archive.document_id == doc.id).order_by(Archive.id.desc()))

    pdf = _InvoicePDF(company, doc)
    pdf.alias_nb_pages()
    pdf.add_page()

    # Title + status
    is_credit = doc.doc_type == "credit_note"
    pdf.set_font("DejaVu", "B", 13)
    pdf.set_text_color(20, 30, 50)
    title = "Credit Note / إشعار خصم" if is_credit else "Tax Invoice / فاتورة ضريبية"
    pdf.cell(120, 8, _txt(title), align="L")
    pdf.set_font("DejaVu", "B", 10)
    status = doc.state.upper()
    color = (40, 160, 110) if doc.state == "accepted" else (200, 70, 70) if doc.state in ("rejected", "dead_letter") else (120, 130, 150)
    pdf.set_text_color(*color)
    pdf.cell(62, 8, status, align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(20, 30, 50)
    pdf.set_font("DejaVu", "", 10)
    pdf.cell(0, 6, f"{doc.name}   ·   {doc.issue_date}", align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # Buyer block
    pdf.set_font("DejaVu", "B", 10)
    pdf.cell(0, 6, _txt("Buyer / المشتري"), align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", "", 9.5)
    pdf.cell(0, 5.5, _txt(doc.partner_name), align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 5.5, f"TIN: {doc.partner_tax_id or '—'}   ·   {canonical['partner'].get('country', company.country_code)}",
             align="L", new_x="LMARGIN", new_y="NEXT")
    if canonical["partner"].get("address"):
        pdf.cell(0, 5.5, _txt(canonical["partner"]["address"]), align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # Lines table
    cols = [("#", 7), ("Description / الصنف", 55), ("Qty", 12), ("Unit", 16), ("Disc%", 12),
            ("Tax%", 12), ("Net", 22), ("Tax", 22), ("Total", 24)]
    pdf.set_font("DejaVu", "B", 8)
    pdf.set_fill_color(235, 240, 248)
    pdf.set_text_color(40, 55, 80)
    for label, w in cols:
        pdf.cell(w, 7, _txt(label), border=0, fill=True, align="C" if w < 20 else "L")
    pdf.ln()
    pdf.set_font("DejaVu", "", 8)
    pdf.set_text_color(25, 30, 45)
    for i, line in enumerate(breakdown["lines"], start=1):
        raw = canonical["lines"][i - 1]
        if pdf.get_y() > 250:
            pdf.add_page()
        vals = [
            (str(i), 7, "C"), (_txt(raw["name"][:40]), 55, "L"),
            (f"{raw['quantity']:g}", 12, "C"), (_txt(raw["uom"]), 16, "C"),
            (f"{raw.get('discount_pct', 0):g}", 12, "C"), (f"{line['rate']:g}", 12, "C"),
            (f"{line['net']:,.2f}", 22, "R"), (f"{line['tax']:,.2f}", 22, "R"), (f"{line['total']:,.2f}", 24, "R"),
        ]
        for text, w, align in vals:
            pdf.cell(w, 6.5, text, border=0, align=align)
        pdf.ln()
    pdf.ln(2)

    # Totals (right-aligned two-column block: 118 spacer + 36 label + 28 value = 182mm)
    pdf.set_font("DejaVu", "B", 9.5)
    pdf.cell(118, 6, "", align="L")
    pdf.cell(36, 6, _txt("Net / الصافي"), align="R")
    pdf.cell(28, 6, f"{breakdown['net_total']:,.2f}", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(118, 6, "", align="L")
    pdf.cell(36, 6, _txt("Tax / الضريبة"), align="R")
    pdf.cell(28, 6, f"{breakdown['tax_total']:,.2f}", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", "B", 10.5)
    pdf.set_text_color(16, 90, 80)
    pdf.cell(118, 7, "", align="L")
    pdf.cell(36, 7, _txt("Total / الإجمالي"), align="R")
    pdf.cell(28, 7, f"{breakdown['gross_total']:,.2f}", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", "", 8.5)
    pdf.cell(118, 5, "", align="L")
    pdf.cell(64, 5, f"({doc.currency})", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(25, 30, 45)
    pdf.ln(2)

    # Tax breakdown by code + QR
    pdf.set_font("DejaVu", "", 8.5)
    for t in breakdown["totals_by_code"]:
        pdf.cell(0, 5, f"{t['code']} ({t['rate']:g}%):  base {t['base']:,.2f}  ·  tax {t['tax']:,.2f}",
                 align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    qr_payload = json.dumps({
        "seller": company.tax_registration_number, "invoice": doc.name, "date": doc.issue_date,
        "total": breakdown["gross_total"], "tax": breakdown["tax_total"],
        "uuid": doc.submission_uuid or doc.id,
    }, ensure_ascii=False)
    qr_img = qrcode.make(qr_payload).get_image()  # PIL.Image for fpdf2
    y_qr = pdf.get_y()
    pdf.image(qr_img, x=14, y=y_qr, w=28)

    pdf.set_xy(46, y_qr)
    pdf.set_font("DejaVu", "B", 9)
    pdf.cell(0, 5.5, _txt("Submission / الإرسال"), align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.set_xy(46, pdf.get_y())
    pdf.set_font("DejaVu", "", 8)
    pdf.multi_cell(150, 4.6,
                   f"UUID: {doc.submission_uuid or '—'}\n"
                   f"Authority ref: {doc.authority_ref or '—'}\n"
                   f"Signature: {archive.signer_fingerprint if archive else '—'}\n"
                   f"Signed at: {archive.signed_at.isoformat() if archive else '—'}\n"
                   f"Retention: {archive.retention_years if archive else '—'} years", align="L")
    if doc.rejection_reason:
        pdf.ln(2)
        pdf.set_text_color(200, 70, 70)
        pdf.set_font("DejaVu", "", 8.5)
        pdf.multi_cell(0, 4.6, _txt(f"Rejection / الرفض: {doc.rejection_code or ''} — {doc.rejection_reason}"))

    return bytes(pdf.output())
