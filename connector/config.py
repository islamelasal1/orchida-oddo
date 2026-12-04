"""Runtime settings (env-driven, sensible demo defaults)."""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    # Storage -------------------------------------------------------------
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("ORCHIDA_DATA_DIR", "data")))
    database_url: str = field(default_factory=lambda: os.environ.get("ORCHIDA_DATABASE_URL", ""))

    # Security ------------------------------------------------------------
    admin_token: str = field(default_factory=lambda: os.environ.get("ORCHIDA_ADMIN_TOKEN", "orchida-admin-demo"))
    fernet_key: str = field(default_factory=lambda: os.environ.get("ORCHIDA_FERNET_KEY", ""))
    webhook_max_skew_seconds: int = 300

    # Workers / queue -----------------------------------------------------
    broker: str = field(default_factory=lambda: os.environ.get("ORCHIDA_BROKER", "db"))  # db | redis | rabbitmq
    redis_url: str = field(default_factory=lambda: os.environ.get("ORCHIDA_REDIS_URL", "redis://localhost:6379/0"))
    rabbitmq_url: str = field(default_factory=lambda: os.environ.get("ORCHIDA_RABBITMQ_URL", "amqp://guest:guest@localhost:5672/"))
    worker_count: int = field(default_factory=lambda: int(os.environ.get("ORCHIDA_WORKERS", "2")))
    poll_interval: float = 0.25
    retry_base_seconds: float = field(default_factory=lambda: float(os.environ.get("ORCHIDA_RETRY_BASE", "2")))
    retry_cap_seconds: float = 300.0
    retry_max_attempts: int = field(default_factory=lambda: int(os.environ.get("ORCHIDA_RETRY_MAX", "5")))

    # Demo / simulator ----------------------------------------------------
    demo_mode: bool = field(default_factory=lambda: _env_bool("ORCHIDA_DEMO", True))
    autopilot: bool = field(default_factory=lambda: _env_bool("ORCHIDA_AUTOPILOT", True))
    autopilot_interval: float = field(default_factory=lambda: float(os.environ.get("ORCHIDA_AUTOPILOT_INTERVAL", "7")))
    sim_latency_min: float = 0.6
    sim_latency_max: float = 2.2

    # Transport: "sim" (in-process Orchida simulator) or "http" (real API).
    # Defaults to sim in demo mode, http otherwise.
    transport: str = field(default_factory=lambda: os.environ.get("ORCHIDA_TRANSPORT", ""))
    sim_inline: bool = field(default_factory=lambda: _env_bool("ORCHIDA_SIM_INLINE", False))
    orchida_base_url: str = field(default_factory=lambda: os.environ.get("ORCHIDA_BASE_URL", "https://api.orchidatax.example"))
    orchida_tls_cert: str = field(default_factory=lambda: os.environ.get("ORCHIDA_TLS_CERT", ""))
    orchida_tls_key: str = field(default_factory=lambda: os.environ.get("ORCHIDA_TLS_KEY", ""))

    archive_retention_years: int = 7

    # Default country the whole program opens on (Egypt). Changeable at runtime
    # from the dashboard Settings screen (persisted in app_settings); this env
    # value only seeds the initial default.
    default_country: str = field(default_factory=lambda: os.environ.get("ORCHIDA_DEFAULT_COUNTRY", "EG"))

    # Notifications (roadmap) ----------------------------------------------
    smtp_host: str = field(default_factory=lambda: os.environ.get("ORCHIDA_SMTP_HOST", ""))
    smtp_port: int = field(default_factory=lambda: int(os.environ.get("ORCHIDA_SMTP_PORT", "587")))
    smtp_user: str = field(default_factory=lambda: os.environ.get("ORCHIDA_SMTP_USER", ""))
    smtp_password: str = field(default_factory=lambda: os.environ.get("ORCHIDA_SMTP_PASSWORD", ""))
    smtp_from: str = field(default_factory=lambda: os.environ.get("ORCHIDA_SMTP_FROM", ""))
    smtp_tls: bool = field(default_factory=lambda: _env_bool("ORCHIDA_SMTP_TLS", True))
    sms_provider_url: str = field(default_factory=lambda: os.environ.get("ORCHIDA_SMS_PROVIDER_URL", ""))
    sms_provider_token: str = field(default_factory=lambda: os.environ.get("ORCHIDA_SMS_PROVIDER_TOKEN", ""))
    cert_check_interval: float = field(default_factory=lambda: float(os.environ.get("ORCHIDA_CERT_CHECK_INTERVAL", "300")))

    # Live tax engines (roadmap) --------------------------------------------
    tax_engine_url: str = field(default_factory=lambda: os.environ.get("ORCHIDA_TAX_ENGINE_URL", ""))

    def finalize(self) -> "Settings":
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if not self.database_url:
            self.database_url = f"sqlite:///{(self.data_dir / 'connector.db').as_posix()}"
        if not self.fernet_key:
            key_file = self.data_dir / "fernet.key"
            if key_file.exists():
                self.fernet_key = key_file.read_text().strip()
            else:
                from cryptography.fernet import Fernet

                self.fernet_key = Fernet.generate_key().decode()
                key_file.write_text(self.fernet_key)
                try:
                    key_file.chmod(0o600)
                except OSError:
                    pass
        if not self.admin_token:
            self.admin_token = secrets.token_urlsafe(24)
        if not self.transport:
            self.transport = "sim" if self.demo_mode else "http"
        return self
