"""Legal-archive export & verification CLI (7-year retention tooling)."""
import json
import subprocess
import sys
import tarfile
from pathlib import Path

from sqlalchemy import select

from connector import orchestrator
from connector.models import Archive, Company
from conftest import drain_jobs, invoice_payload

ROOT = Path(__file__).resolve().parent.parent


def test_archive_export_and_verify(env, company, tmp_path):
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        orchestrator.create_outbound(s, env.ctx, c, invoice_payload(odoo_id=801))
        orchestrator.create_outbound(s, env.ctx, c, invoice_payload(odoo_id=802))
        s.commit()
    drain_jobs(env)
    with env.sessions() as s:
        assert s.scalar(select(Archive).limit(1)) is not None

    out = tmp_path / "backup.tar.gz"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "archive_export.py"), "--out", str(out)],
        capture_output=True, text=True,
        env={"ORCHIDA_DATA_DIR": str(env.settings.data_dir),
             "ORCHIDA_DATABASE_URL": env.settings.database_url,
             "ORCHIDA_FERNET_KEY": env.settings.fernet_key,
             "ORCHIDA_DEMO": "0", "PATH": "/usr/bin:/bin:/usr/local/bin"},
    )
    assert proc.returncode == 0, proc.stderr
    assert "2 valid, 0 invalid" in proc.stdout
    with tarfile.open(out) as tar:
        names = tar.getnames()
        assert "manifest.json" in names
        manifest = json.load(tar.extractfile("manifest.json"))
        assert len(manifest) == 2
        assert all(m["signature_valid"] and m["retention_years"] == 7 for m in manifest)
        envelopes = [n for n in names if n.endswith(".envelope")]
        assert len(envelopes) == 2

    # verify-only mode also passes
    proc2 = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "archive_export.py"), "--verify-only"],
        capture_output=True, text=True,
        env={"ORCHIDA_DATA_DIR": str(env.settings.data_dir),
             "ORCHIDA_DATABASE_URL": env.settings.database_url,
             "ORCHIDA_FERNET_KEY": env.settings.fernet_key,
             "ORCHIDA_DEMO": "0", "PATH": "/usr/bin:/bin:/usr/local/bin"},
    )
    assert proc2.returncode == 0
    assert "0 invalid" in proc2.stdout
