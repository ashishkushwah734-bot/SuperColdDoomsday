import io
import json
import os

import pytest
from backend.app.core.config import Settings
from backend.app.core.crypto import AES256GCMCipher
from backend.app.core.upload_guard import sanitize_upload_bytes, sniff_magic_bytes
from backend.app.main import create_app
from backend.tests.conftest import make_synthetic_bill_jpeg
from cryptography.exceptions import InvalidTag
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image


def test_magic_byte_rejects_html_masquerading_as_jpeg():
    payload = b"<html><script>alert(1)</script></html>"
    with pytest.raises(HTTPException) as exc:
        sniff_magic_bytes(payload)
    assert exc.value.status_code == 415


def test_pdf_javascript_payload_is_rejected():
    evil_pdf = b"%PDF-1.7\n1 0 obj\n<< /OpenAction << /JS (app.alert(1)) >> >>\n%%EOF"
    with pytest.raises(HTTPException) as exc:
        sanitize_upload_bytes(evil_pdf, max_bytes=1024 * 1024, max_pixels=25_000_000)
    assert exc.value.status_code == 400


def test_exif_metadata_is_stripped_and_decompression_bomb_blocked():
    img = Image.new("RGB", (320, 240), (200, 200, 200))
    exif = img.getexif()
    exif[0x010E] = "Sensitive Camera GPS Metadata"
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    raw = buf.getvalue()
    assert b"Sensitive Camera" in raw

    cleaned = sanitize_upload_bytes(raw, max_bytes=5_000_000, max_pixels=25_000_000)
    assert b"Sensitive Camera" not in cleaned.content

    with pytest.raises(HTTPException) as bomb_exc:
        sanitize_upload_bytes(raw, max_bytes=5_000_000, max_pixels=10_000)
    assert bomb_exc.value.status_code == 400


def test_aes_gcm_rejects_aad_tampering():
    cipher = AES256GCMCipher(os.urandom(32))
    sealed = cipher.encrypt(b"sensitive-bill-bytes", aad=b"job-1")
    assert cipher.decrypt(sealed, aad=b"job-1") == b"sensitive-bill-bytes"
    with pytest.raises(InvalidTag):
        cipher.decrypt(sealed, aad=b"job-2")


def test_rate_limiter_returns_429_with_retry_after(tmp_path):
    cfg = Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{(tmp_path / 'rl.db').as_posix()}",
        queue_backend="memory",
        storage_backend="local_memory",
        extraction_provider="replay",
        rate_limit_per_ip_per_min=50,
        rate_limit_upload_per_min=2,
    )
    app = create_app(cfg)
    jpg = make_synthetic_bill_jpeg()
    with TestClient(app) as client:
        tok = client.post("/api/v1/auth/guest").json()["access_token"]
        headers = {"Authorization": f"Bearer {tok}"}
        for _ in range(2):
            resp = client.post(
                "/api/v1/audits",
                headers=headers,
                data={
                    "dpdp_consent_accepted": "true",
                    "page_roles_json": json.dumps(["itemized_bill"]),
                },
                files=[("files", ("bill.jpg", jpg, "image/jpeg"))],
            )
            assert resp.status_code == 202
        blocked = client.post(
            "/api/v1/audits",
            headers=headers,
            data={
                "dpdp_consent_accepted": "true",
                "page_roles_json": json.dumps(["itemized_bill"]),
            },
            files=[("files", ("bill.jpg", jpg, "image/jpeg"))],
        )
        assert blocked.status_code == 429
        assert "Retry-After" in blocked.headers
