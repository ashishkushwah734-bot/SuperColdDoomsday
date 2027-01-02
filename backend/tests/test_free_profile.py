import json
import time
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from backend.app.core.config import Settings
from backend.app.core.storage import (
    LocalMemoryObjectStore,
    S3EncryptedStorage,
    SupabaseStorageBackend,
)
from backend.app.db.models import AuditJob, AuditPage, User
from backend.app.db.session import DatabaseManager, _prepare_asyncpg_dsn
from backend.app.main import create_app
from backend.app.workers.retention import purge_expired_artifacts_once
from backend.tests.conftest import make_synthetic_bill_jpeg
from fastapi.testclient import TestClient


def test_free_single_node_allows_no_redis_and_supabase_storage():
    from scripts.generate_prod_secrets import generate_secrets_dict

    gen = generate_secrets_dict()
    cfg = Settings(
        app_env="production",
        deploy_profile="free_single_node",
        web_concurrency=4,
        database_url="postgresql://postgres.ref:secret@aws-0-us-east-1.pooler.supabase.com:6543/postgres",
        redis_url="",
        storage_backend="supabase",
        supabase_url="https://amgrxlqmtlbwluzwvkib.supabase.co",
        supabase_service_key="sb-secret-test-key",
        cors_allowed_origins="https://medrecon.vercel.app",
        extraction_provider="gemini",
        gemini_api_key="gem-key",
        aes_master_key_b64=gen["AES_MASTER_KEY_B64"],
        jwt_ed25519_private_key_pem=gen["JWT_ED25519_PRIVATE_KEY_PEM"],
        jwt_ed25519_public_key_pem=gen["JWT_ED25519_PUBLIC_KEY_PEM"],
    )
    assert cfg.web_concurrency == 1
    assert cfg.queue_backend == "memory"


def test_asyncpg_dsn_forces_ssl_and_pgbouncer_for_supabase():
    dsn, connect_args = _prepare_asyncpg_dsn(
        "postgresql+asyncpg://postgres.ref:pw@aws-0-us-east-1.pooler.supabase.com:6543/postgres",
        use_pgbouncer=False,
    )
    assert dsn.endswith(":6543/postgres")
    assert connect_args["ssl"] == "require"
    assert connect_args["statement_cache_size"] == 0
    assert connect_args["prepared_statement_cache_size"] == 0


def test_s3_storage_enables_path_style_for_custom_endpoint():
    from scripts.generate_prod_secrets import generate_secrets_dict

    gen = generate_secrets_dict()
    cfg = Settings(
        app_env="test",
        storage_backend="s3",
        s3_endpoint_url="https://amgrxlqmtlbwluzwvkib.storage.supabase.co/storage/v1/s3",
        s3_region="us-east-1",
        s3_bucket="medrecon-artifacts",
        s3_access_key="ak",
        s3_secret_key="sk",
        aes_master_key_b64=gen["AES_MASTER_KEY_B64"],
    )
    store = S3EncryptedStorage(cfg)
    assert store._boto_config.s3 == {"addressing_style": "path"}


@pytest.mark.asyncio
async def test_supabase_storage_backend_encrypt_sign_and_purge():
    from scripts.generate_prod_secrets import generate_secrets_dict

    gen = generate_secrets_dict()
    objects: dict[str, tuple[bytes, datetime]] = {}
    deleted_keys: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.method == "GET" and path == "/storage/v1/bucket/medrecon-artifacts":
            return httpx.Response(200, json={"id": "medrecon-artifacts", "public": False})
        if request.method == "POST" and path.startswith("/storage/v1/object/sign/medrecon-artifacts/"):
            return httpx.Response(200, json={"signedURL": "/object/sign/medrecon-artifacts/crop?token=abc"})
        if request.method == "POST" and path == "/storage/v1/object/list/medrecon-artifacts":
            body = json.loads(request.content.decode("utf-8"))
            if body.get("prefix") == "jobs":
                items = [
                    {
                        "id": f"id-{idx}",
                        "name": key.removeprefix("jobs/"),
                        "created_at": created.isoformat(),
                    }
                    for idx, (key, (_, created)) in enumerate(objects.items())
                    if key.startswith("jobs/")
                ]
                return httpx.Response(200, json=items)
            return httpx.Response(200, json=[])
        if request.method == "POST" and path.startswith("/storage/v1/object/medrecon-artifacts/"):
            key = path.removeprefix("/storage/v1/object/medrecon-artifacts/")
            objects[key] = (request.content, datetime.now(UTC) - timedelta(hours=30))
            return httpx.Response(200, json={"Key": key})
        if request.method == "GET" and path.startswith("/storage/v1/object/medrecon-artifacts/"):
            key = path.removeprefix("/storage/v1/object/medrecon-artifacts/")
            if key not in objects:
                return httpx.Response(404, json={"error": "not_found"})
            return httpx.Response(200, content=objects[key][0])
        if request.method == "DELETE" and path == "/storage/v1/object/medrecon-artifacts":
            body = json.loads(request.content.decode("utf-8"))
            for key in body.get("prefixes", []):
                objects.pop(key, None)
                deleted_keys.append(key)
            return httpx.Response(200, json=[])
        return httpx.Response(404)

    cfg = Settings(
        app_env="test",
        storage_backend="supabase",
        supabase_url="https://amgrxlqmtlbwluzwvkib.supabase.co",
        supabase_service_key="sb-secret-key",
        s3_bucket="medrecon-artifacts",
        aes_master_key_b64=gen["AES_MASTER_KEY_B64"],
    )
    backend = SupabaseStorageBackend(cfg, transport=httpx.MockTransport(handler))
    assert await backend.verify_connectivity() is True

    await backend.put_encrypted("jobs/j1/raw/page_0.jpg", b"secret-bill", aad="j1")
    assert objects["jobs/j1/raw/page_0.jpg"][0] != b"secret-bill"
    decrypted = await backend.get_decrypted("jobs/j1/raw/page_0.jpg", aad="j1")
    assert decrypted == b"secret-bill"

    signed = await backend.generate_presigned_get_url("jobs/j1/proofs/crop.jpg", expires_seconds=120)
    assert signed == "https://amgrxlqmtlbwluzwvkib.supabase.co/storage/v1/object/sign/medrecon-artifacts/crop?token=abc"

    purged = await backend.purge_expired_objects(datetime.now(UTC) - timedelta(hours=24))
    assert purged == 1
    assert deleted_keys == ["jobs/j1/raw/page_0.jpg"]


@pytest.mark.asyncio
async def test_hourly_retention_purge_deletes_expired_jobs_and_keeps_active(tmp_path):
    from scripts.generate_prod_secrets import generate_secrets_dict

    gen = generate_secrets_dict()
    cfg = Settings(
        app_env="test",
        deploy_profile="free_single_node",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'retention.db'}",
        storage_backend="local_memory",
        aes_master_key_b64=gen["AES_MASTER_KEY_B64"],
    )
    db_mgr = DatabaseManager(cfg)
    await db_mgr.create_tables()
    storage = LocalMemoryObjectStore(cfg)

    expired_job_id = uuid.uuid4()
    active_job_id = uuid.uuid4()
    user_id = uuid.uuid4()
    now = datetime.now(UTC)

    await storage.put_encrypted(f"jobs/{expired_job_id}/raw/page_0.jpg", b"old-img", aad=str(expired_job_id))
    await storage.put_encrypted(f"jobs/{active_job_id}/raw/page_0.jpg", b"fresh-img", aad=str(active_job_id))

    async with db_mgr.session_factory() as session:
        session.add(User(id=user_id, email="ret@medrecon.in", password_hash="hash", role="user"))
        session.add(
            AuditJob(
                id=expired_job_id,
                user_id=user_id,
                status="completed",
                report_payload={"bill_total_inr": "100.00"},
                created_at=now - timedelta(hours=30),
                expires_at=now - timedelta(hours=6),
            )
        )
        session.add(
            AuditPage(
                job_id=expired_job_id,
                page_index=0,
                raw_object_key=f"jobs/{expired_job_id}/raw/page_0.jpg",
            )
        )
        session.add(
            AuditJob(
                id=active_job_id,
                user_id=user_id,
                status="completed",
                report_payload={"bill_total_inr": "200.00"},
                created_at=now - timedelta(hours=1),
                expires_at=now + timedelta(hours=23),
            )
        )
        await session.commit()

    purged_jobs, _ = await purge_expired_artifacts_once(db_mgr, storage, artifact_ttl_hours=24)
    assert purged_jobs == 1
    assert await storage.get_decrypted(f"jobs/{expired_job_id}/raw/page_0.jpg", aad=str(expired_job_id)) is None
    assert await storage.get_decrypted(f"jobs/{active_job_id}/raw/page_0.jpg", aad=str(active_job_id)) == b"fresh-img"

    async with db_mgr.session_factory() as session:
        old_job = await session.get(AuditJob, expired_job_id)
        new_job = await session.get(AuditJob, active_job_id)
        assert old_job is not None and old_job.status == "purged" and old_job.report_payload is None
        assert new_job is not None and new_job.status == "completed"

    await db_mgr.dispose()


def test_free_single_node_embedded_worker_executes_upload_to_completion(tmp_path):
    from scripts.generate_prod_secrets import generate_secrets_dict

    gen = generate_secrets_dict()
    cfg = Settings(
        app_env="test",
        deploy_profile="free_single_node",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'free_e2e.db'}",
        queue_backend="memory",
        redis_url="",
        storage_backend="local_memory",
        extraction_provider="replay",
        aes_master_key_b64=gen["AES_MASTER_KEY_B64"],
        jwt_ed25519_private_key_pem=gen["JWT_ED25519_PRIVATE_KEY_PEM"],
        jwt_ed25519_public_key_pem=gen["JWT_ED25519_PUBLIC_KEY_PEM"],
    )
    app = create_app(cfg)
    bill_img = make_synthetic_bill_jpeg()

    with TestClient(app) as client:
        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json()["deploy_profile"] == "free_single_node"
        assert ready.json()["redis"] == "memory"

        token = client.post("/api/v1/auth/guest").json()["access_token"]
        created = client.post(
            "/api/v1/audits",
            headers={"Authorization": f"Bearer {token}"},
            data={"dpdp_consent_accepted": "true"},
            files=[("files", ("bill.jpg", bill_img, "image/jpeg"))],
        )
        assert created.status_code == 202
        job_id = created.json()["job_id"]

        for _ in range(40):
            st = client.get(
                f"/api/v1/audits/{job_id}/status",
                headers={"Authorization": f"Bearer {token}"},
            )
            if st.json()["status"] == "completed":
                break
            time.sleep(0.08)
        assert st.json()["status"] == "completed"
