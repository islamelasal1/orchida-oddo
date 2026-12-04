#!/usr/bin/env python3
"""Legal-archive export & signature verification (7-year retention compliance).

Exports every signed submission envelope (decrypted) together with its signature,
signer fingerprint and document metadata into a tar.gz for off-site retention,
and/or verifies all archive signatures against the companies' public keys.

Usage:
    python3 scripts/archive_export.py --out backup.tar.gz [--company ORCH-EG]
    python3 scripts/archive_export.py --verify-only [--company ORCH-EG]

Reads ORCHIDA_DATA_DIR / ORCHIDA_DATABASE_URL / ORCHIDA_FERNET_KEY like the app.
"""
from __future__ import annotations

import argparse
import io
import json
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from connector.config import Settings  # noqa: E402
from connector.db import make_engine, make_sessionmaker  # noqa: E402
from connector.models import Archive, Company, Document  # noqa: E402
from connector.security import decrypt_text, init_crypto, verify_signature  # noqa: E402


def iter_archives(session, company_code: str | None):
    stmt = select(Archive, Document, Company).join(Document, Archive.document_id == Document.id) \
        .join(Company, Document.company_id == Company.id).order_by(Archive.id)
    if company_code:
        stmt = stmt.where(Company.code == company_code)
    yield from session.execute(stmt).all()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", help="output tar.gz path")
    ap.add_argument("--company", help="limit to a company code")
    ap.add_argument("--verify-only", action="store_true", help="verify signatures, write nothing")
    args = ap.parse_args()
    if not args.verify_only and not args.out:
        ap.error("--out is required unless --verify-only")

    settings = Settings().finalize()
    init_crypto(settings.fernet_key)
    sessions = make_sessionmaker(make_engine(settings.database_url))

    ok = bad = 0
    tar = tarfile.open(args.out, "w:gz") if args.out else None
    manifest = []
    try:
        with sessions() as s:
            for arc, doc, comp in iter_archives(s, args.company):
                envelope = decrypt_text(arc.content_encrypted)
                valid = verify_signature(comp.public_key_pem, envelope.encode(), arc.signature_b64)
                ok += valid
                bad += not valid
                status = "OK " if valid else "BAD"
                print(f"[{status}] {comp.code} {doc.name} archive#{arc.id} ({arc.format})")
                if tar is not None:
                    base = f"{comp.code}/{doc.id}"
                    meta = {
                        "archive_id": arc.id, "document_id": doc.id, "company": comp.code,
                        "name": doc.name, "doc_type": doc.doc_type, "state": doc.state,
                        "format": arc.format, "signature_b64": arc.signature_b64,
                        "signer_fingerprint": arc.signer_fingerprint,
                        "signed_at": arc.signed_at.isoformat(), "retention_years": arc.retention_years,
                        "signature_valid": valid,
                        "exported_at": datetime.now(timezone.utc).isoformat(),
                    }
                    for suffix, data in ((".envelope", envelope), (".meta.json", json.dumps(meta, ensure_ascii=False, indent=1))):
                        raw = data.encode()
                        info = tarfile.TarInfo(base + suffix)
                        info.size = len(raw)
                        tar.addfile(info, io.BytesIO(raw))
                    manifest.append(meta)
            if tar is not None:
                raw = json.dumps(manifest, ensure_ascii=False, indent=1).encode()
                info = tarfile.TarInfo("manifest.json")
                info.size = len(raw)
                tar.addfile(info, io.BytesIO(raw))
    finally:
        if tar is not None:
            tar.close()
    print(f"\n{ok} valid, {bad} invalid" + (f" → {args.out}" if args.out else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
