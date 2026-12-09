"""ORM models — multi-company e-invoicing domain."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base
from .security import EncryptedJSON


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    legal_name: Mapped[str] = mapped_column(String(200), default="")
    country_code: Mapped[str] = mapped_column(String(2))  # EG / AE / SA / MA / OM
    tax_registration_number: Mapped[str] = mapped_column(String(40))
    activity_code: Mapped[str] = mapped_column(String(20), default="4620")
    currency: Mapped[str] = mapped_column(String(8), default="EGP")
    adapter_key: Mapped[str] = mapped_column(String(32), default="eta_eg")
    branch: Mapped[str] = mapped_column(String(60), default="0")

    # National address (ZATCA KSA-3 seller address / ETA issuer.address).
    # Optional elsewhere; provisioning and the setup wizard collect them.
    street: Mapped[str] = mapped_column(String(200), default="")
    building_number: Mapped[str] = mapped_column(String(20), default="")
    district: Mapped[str] = mapped_column(String(120), default="")
    city: Mapped[str] = mapped_column(String(120), default="")
    region: Mapped[str] = mapped_column(String(120), default="")  # governate / province
    postal_code: Mapped[str] = mapped_column(String(20), default="")
    plot_identification: Mapped[str] = mapped_column(String(20), default="")

    # Signing identity (private key encrypted at rest)
    signing_key_encrypted: Mapped[str] = mapped_column(Text, default="")
    public_key_pem: Mapped[str] = mapped_column(Text, default="")
    cert_expires_at: Mapped[datetime | None] = mapped_column(Date, nullable=True)

    # Orchida connection
    webhook_secret: Mapped[str] = mapped_column(Text, default="")  # encrypted
    orchida_client_id: Mapped[str] = mapped_column(String(80), default="")
    orchida_client_secret_encrypted: Mapped[str] = mapped_column(Text, default="")

    # Odoo connection (used by the JSON-RPC client in production)
    odoo_url: Mapped[str] = mapped_column(String(200), default="")
    odoo_db: Mapped[str] = mapped_column(String(80), default="")
    odoo_user: Mapped[str] = mapped_column(String(80), default="")
    odoo_api_key_encrypted: Mapped[str] = mapped_column(Text, default="")

    validation_overrides: Mapped[dict | None] = mapped_column(EncryptedJSON, nullable=True)
    # Notifications (roadmap: multi-channel alerts)
    alert_email: Mapped[str] = mapped_column(String(160), default="")
    alert_phone: Mapped[str] = mapped_column(String(30), default="")
    notification_channels: Mapped[list | None] = mapped_column(EncryptedJSON, nullable=True)  # ["in_app","email","sms"]
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    documents: Mapped[list["Document"]] = relationship(back_populates="company")


class AppSetting(Base):
    """Runtime app settings (key/value), e.g. the default country (Egypt)."""
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id"), nullable=True)
    label: Mapped[str] = mapped_column(String(120), default="")
    role: Mapped[str] = mapped_column(String(20), default="integration")  # admin/accountant/viewer/integration
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    prefix: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    batch_id: Mapped[str | None] = mapped_column(ForeignKey("batches.id"), nullable=True, index=True)
    direction: Mapped[str] = mapped_column(String(10))  # outbound / inbound
    doc_type: Mapped[str] = mapped_column(String(20))  # invoice / credit_note / supplier_invoice
    odoo_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    name: Mapped[str] = mapped_column(String(80))
    partner_name: Mapped[str] = mapped_column(String(200), default="")
    partner_tax_id: Mapped[str] = mapped_column(String(40), default="")
    currency: Mapped[str] = mapped_column(String(8), default="EGP")
    amount_untaxed: Mapped[float] = mapped_column(Float, default=0)
    amount_tax: Mapped[float] = mapped_column(Float, default=0)
    amount_total: Mapped[float] = mapped_column(Float, default=0)
    issue_date: Mapped[str] = mapped_column(String(10), default="")

    state: Mapped[str] = mapped_column(String(20), default="posted", index=True)
    submission_uuid: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    authority_ref: Mapped[str | None] = mapped_column(String(80), nullable=True)
    rejection_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    payload: Mapped[dict | None] = mapped_column(EncryptedJSON, nullable=True)  # encrypted at rest
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    company: Mapped[Company] = relationship(back_populates="documents")
    events: Mapped[list["AuditEvent"]] = relationship(
        back_populates="document", order_by="AuditEvent.id", cascade="all, delete-orphan"
    )

    __table_args__ = (Index("ix_documents_company_state", "company_id", "state"),)


class Job(Base):
    """Durable queue item. Survives restarts; claimed atomically by workers."""

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), index=True)
    kind: Mapped[str] = mapped_column(String(24))  # outbound_submit / inbound_bill
    state: Mapped[str] = mapped_column(String(12), default="pending", index=True)  # pending/running/done/dead
    run_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    locked_by: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id"), nullable=True, index=True)
    document_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True, index=True)
    actor: Mapped[str] = mapped_column(String(80))
    action: Mapped[str] = mapped_column(String(40))
    from_state: Mapped[str | None] = mapped_column(String(20), nullable=True)
    to_state: Mapped[str | None] = mapped_column(String(20), nullable=True)
    detail: Mapped[dict | None] = mapped_column(EncryptedJSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)

    document: Mapped[Document | None] = relationship(back_populates="events")


class MappingRule(Base):
    __tablename__ = "mapping_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    kind: Mapped[str] = mapped_column(String(12))  # uom / tax / payment
    source: Mapped[str] = mapped_column(String(60))  # Odoo value
    target: Mapped[str] = mapped_column(String(20))  # platform code
    label: Mapped[str] = mapped_column(String(120), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    __table_args__ = (UniqueConstraint("company_id", "kind", "source", name="uq_mapping"),)


class PartnerProfile(Base):
    __tablename__ = "partner_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    odoo_partner_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    name: Mapped[str] = mapped_column(String(200))
    tax_id: Mapped[str] = mapped_column(String(40), default="")
    country_code: Mapped[str] = mapped_column(String(2), default="EG")
    buyer_type: Mapped[str] = mapped_column(String(12), default="business")  # business / person / foreign
    address: Mapped[str] = mapped_column(String(300), default="")
    email: Mapped[str] = mapped_column(String(120), default="")
    issues: Mapped[list | None] = mapped_column(EncryptedJSON, nullable=True)

    __table_args__ = (UniqueConstraint("company_id", "odoo_partner_id", name="uq_partner"),)


class Archive(Base):
    """Legally retained, encrypted + signed submission envelope."""

    __tablename__ = "archives"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), index=True)
    format: Mapped[str] = mapped_column(String(12))  # json / ubl_xml
    content_encrypted: Mapped[str] = mapped_column(Text)
    signature_b64: Mapped[str] = mapped_column(Text)
    signer_fingerprint: Mapped[str] = mapped_column(String(40))
    signed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    retention_years: Mapped[int] = mapped_column(Integer, default=7)


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event_type: Mapped[str] = mapped_column(String(40), default="")
    signature_valid: Mapped[bool] = mapped_column(Boolean, default=False)
    payload: Mapped[dict | None] = mapped_column(EncryptedJSON, nullable=True)
    processed: Mapped[bool] = mapped_column(Boolean, default=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class SupplierWebhookReceipt(Base):
    """Durable, company-scoped idempotency record for inbound supplier events."""

    __tablename__ = "supplier_webhook_receipts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    event_key: Mapped[str] = mapped_column(String(80), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    document_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    __table_args__ = (UniqueConstraint("company_id", "event_key", name="uq_supplier_webhook_receipt"),)


class Batch(Base):
    """Month-end / bulk submission group (roadmap: batch processing)."""

    __tablename__ = "batches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    label: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Notification(Base):
    """In-app notification (roadmap: multi-channel alerts)."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id"), nullable=True, index=True)
    document_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    event_type: Mapped[str] = mapped_column(String(30))  # rejection / dead_letter / cert_expiry / batch_completed
    severity: Mapped[str] = mapped_column(String(10), default="info")  # info / warning / error
    title: Mapped[str] = mapped_column(String(200))
    title_en: Mapped[str] = mapped_column(String(200), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    body_en: Mapped[str] = mapped_column(Text, default="")
    channels: Mapped[list | None] = mapped_column(EncryptedJSON, nullable=True)
    read: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class OutboxMessage(Base):
    """Email / SMS delivery log. Demo mode logs; production sends via SMTP/HTTP."""

    __tablename__ = "outbox_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    channel: Mapped[str] = mapped_column(String(10))  # email / sms
    recipient: Mapped[str] = mapped_column(String(160))
    subject: Mapped[str] = mapped_column(String(200), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(12), default="logged")  # logged / sent / failed
    provider_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class MockOdooMove(Base):
    """Demo-only mirror of Odoo account.move rows (simulated ERP)."""

    __tablename__ = "mock_odoo_moves"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    odoo_id: Mapped[int] = mapped_column(Integer)
    move_type: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(80))
    partner: Mapped[str] = mapped_column(String(200), default="")
    amount_total: Mapped[float] = mapped_column(Float, default=0)
    currency: Mapped[str] = mapped_column(String(8), default="EGP")
    state: Mapped[str] = mapped_column(String(12), default="posted")  # posted / draft
    orchida_state: Mapped[str] = mapped_column(String(20), default="posted")
    submission_uuid: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    __table_args__ = (UniqueConstraint("company_id", "odoo_id", name="uq_mock_move"),)
