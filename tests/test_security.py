import sqlite3
import time

from connector import orchestrator
from connector.models import Company, Document
from connector.security import (
    decrypt_text, encrypt_text, generate_api_key, generate_signing_keypair, hash_key,
    sign_payload, verify_signature, verify_webhook_signature, webhook_signature,
)
from conftest import drain_jobs, invoice_payload


def test_encryption_roundtrip(env):
    token = encrypt_text("بيانات حساسة — sensitive")
    assert token != "بيانات حساسة — sensitive"
    assert decrypt_text(token) == "بيانات حساسة — sensitive"


def test_payload_encrypted_at_rest(env, company):
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        doc = orchestrator.create_outbound(s, env.ctx, c, invoice_payload())
        s.commit()
        doc_id = doc.id
    # read the raw SQLite file — payload column must be ciphertext, not JSON
    db_path = env.settings.database_url.replace("sqlite:///", "")
    conn = sqlite3.connect(db_path)
    raw = conn.execute("SELECT payload FROM documents WHERE id=?", (doc_id,)).fetchone()[0]
    conn.close()
    assert raw.startswith("gAAAA")  # Fernet token
    assert "شراء موحد" not in raw
    assert "455128901" not in raw


def test_signing_detects_tampering(env):
    priv, pub = generate_signing_keypair()
    sig = sign_payload(priv, b'{"total":100}')
    assert verify_signature(pub, b'{"total":100}', sig)
    assert not verify_signature(pub, b'{"total":999}', sig)


def test_api_key_hashing():
    key = generate_api_key()
    assert key.startswith("orch_")
    assert hash_key(key) != key
    assert len(hash_key(key)) == 64


def test_webhook_signature_window(env):
    secret = "s3cret"
    ts = str(int(time.time()))
    body = b'{"type":"alert"}'
    sig = webhook_signature(secret, ts, body)
    assert verify_webhook_signature(secret, ts, body, sig)
    assert not verify_webhook_signature(secret, ts, body, "bad")
    assert not verify_webhook_signature(secret, ts, b'{"type":"other"}', sig)
    old = str(int(time.time()) - 4000)
    old_sig = webhook_signature(secret, old, body)
    assert not verify_webhook_signature(secret, old, body, old_sig)  # replay protection
