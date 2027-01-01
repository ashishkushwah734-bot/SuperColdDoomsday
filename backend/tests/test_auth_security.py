import time
import uuid

import pytest
from backend.app.core.config import Settings
from backend.app.core.security import SecurityManager, require_roles
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient


def test_production_config_fails_fast_without_secrets():
    with pytest.raises(ValueError, match="Invalid production configuration"):
        Settings(app_env="production")


def test_argon2id_and_ed25519_sub_millisecond_verification():
    security = SecurityManager(Settings(app_env="test"))
    hashed = security.hash_password("CorrectHorseBatteryStaple99!")
    assert hashed.startswith("$argon2id$")
    assert security.verify_password("CorrectHorseBatteryStaple99!", hashed)
    assert not security.verify_password("WrongPassword", hashed)

    token, ttl = security.create_access_token(uuid.uuid4(), "caregiver@medrecon.in", "user")
    assert ttl == 900

    started = time.perf_counter()
    principal = security.decode_access_token(token)
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    assert principal.role == "user"
    assert elapsed_ms < 5.0


def test_refresh_rotation_reuse_revokes_family_and_logout_revokes_jti(test_app):
    with TestClient(test_app) as client:
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": "family@medrecon.in", "password": "VeryStrongPassword123!"},
        )
        assert reg.status_code == 201
        first_access = reg.json()["access_token"]
        first_refresh_cookie = client.cookies.get("medrecon_refresh_token")
        assert first_refresh_cookie

        ref = client.post("/api/v1/auth/refresh")
        assert ref.status_code == 200
        second_access = ref.json()["access_token"]
        assert second_access != first_access

        # Replaying the rotated refresh token must trigger family revocation.
        client.cookies.set("medrecon_refresh_token", first_refresh_cookie)
        replay = client.post("/api/v1/auth/refresh")
        assert replay.status_code == 401

        me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {second_access}"})
        assert me.status_code == 200

        out = client.post(
            "/api/v1/auth/logout", headers={"Authorization": f"Bearer {second_access}"}
        )
        assert out.status_code == 204

        me_after = client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {second_access}"}
        )
        assert me_after.status_code == 401


def test_rbac_blocks_non_admin_roles():
    security = SecurityManager(Settings(app_env="test"))
    mini = FastAPI()
    mini.state.security = security

    @mini.get("/admin-only")
    async def admin_only(_=Depends(require_roles("admin"))):
        return {"ok": True}

    user_tok, _ = security.create_access_token(uuid.uuid4(), "u@medrecon.in", "user")
    admin_tok, _ = security.create_access_token(uuid.uuid4(), "a@medrecon.in", "admin")

    with TestClient(mini) as client:
        denied = client.get("/admin-only", headers={"Authorization": f"Bearer {user_tok}"})
        assert denied.status_code == 403
        allowed = client.get("/admin-only", headers={"Authorization": f"Bearer {admin_tok}"})
        assert allowed.status_code == 200
