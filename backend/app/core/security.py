import hashlib
import secrets
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from argon2.low_level import Type
from backend.app.core.config import Settings, get_settings
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

_ARGON2 = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

_BEARER_SCHEME = HTTPBearer(auto_error=False)


class RevocationBackend(Protocol):
    async def revoke_jti(self, jti: str, ttl_seconds: int) -> None: ...
    async def is_jti_revoked(self, jti: str) -> bool: ...


class InMemoryRevocationStore:
    def __init__(self) -> None:
        self._revoked: dict[str, float] = {}

    async def revoke_jti(self, jti: str, ttl_seconds: int) -> None:
        self._revoked[jti] = time.monotonic() + max(1, ttl_seconds)

    async def is_jti_revoked(self, jti: str) -> bool:
        exp = self._revoked.get(jti)
        if exp is None:
            return False
        if time.monotonic() >= exp:
            self._revoked.pop(jti, None)
            return False
        return True


class RedisRevocationStore:
    def __init__(self, redis_client: object) -> None:
        self._redis = redis_client

    async def revoke_jti(self, jti: str, ttl_seconds: int) -> None:
        await self._redis.setex(f"revoked:jti:{jti}", max(1, ttl_seconds), "1")

    async def is_jti_revoked(self, jti: str) -> bool:
        return bool(await self._redis.exists(f"revoked:jti:{jti}"))


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    user_id: uuid.UUID
    email: str
    role: str
    jti: str
    exp: int


class SecurityManager:
    def __init__(
        self,
        settings: Settings | None = None,
        revocation_store: RevocationBackend | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.revocation_store = revocation_store or InMemoryRevocationStore()
        self._private_key, self._public_key = self._load_or_generate_ed25519_keys()

    def _load_or_generate_ed25519_keys(self) -> tuple[Ed25519PrivateKey, Ed25519PublicKey]:
        priv_pem = (
            self.settings.jwt_ed25519_private_key_pem.get_secret_value()
            .replace("\\n", "\n")
            .strip()
        )
        pub_pem = self.settings.jwt_ed25519_public_key_pem.replace("\\n", "\n").strip()
        if priv_pem and pub_pem:
            priv = serialization.load_pem_private_key(priv_pem.encode("utf-8"), password=None)
            pub = serialization.load_pem_public_key(pub_pem.encode("utf-8"))
            if not isinstance(priv, Ed25519PrivateKey) or not isinstance(pub, Ed25519PublicKey):
                raise ValueError("Configured JWT keys must be Ed25519 keys")
            return priv, pub

        if self.settings.app_env == "production":
            raise ValueError("Ed25519 keys are required in production")

        priv = Ed25519PrivateKey.generate()
        return priv, priv.public_key()

    @staticmethod
    def hash_password(password: str) -> str:
        return _ARGON2.hash(password)

    @staticmethod
    def verify_password(password: str, password_hash: str) -> bool:
        try:
            return _ARGON2.verify(password_hash, password)
        except (VerifyMismatchError, InvalidHashError):
            return False

    @staticmethod
    def generate_refresh_token() -> tuple[str, str]:
        raw = secrets.token_urlsafe(48)
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        return raw, digest

    @staticmethod
    def hash_refresh_token(raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    def create_access_token(self, user_id: uuid.UUID, email: str, role: str) -> tuple[str, int]:
        now = datetime.now(UTC)
        exp_dt = now + timedelta(seconds=self.settings.jwt_access_ttl_seconds)
        payload = {
            "sub": str(user_id),
            "email": email,
            "role": role,
            "jti": uuid.uuid4().hex,
            "iat": int(now.timestamp()),
            "exp": int(exp_dt.timestamp()),
            "iss": "medrecon-api",
        }
        token = jwt.encode(payload, self._private_key, algorithm="EdDSA")
        return token, self.settings.jwt_access_ttl_seconds

    def decode_access_token(self, token: str) -> AuthenticatedPrincipal:
        try:
            claims = jwt.decode(
                token,
                self._public_key,
                algorithms=["EdDSA"],
                issuer="medrecon-api",
                options={"require": ["sub", "email", "role", "jti", "exp"]},
            )
            return AuthenticatedPrincipal(
                user_id=uuid.UUID(claims["sub"]),
                email=str(claims["email"]),
                role=str(claims["role"]),
                jti=str(claims["jti"]),
                exp=int(claims["exp"]),
            )
        except (jwt.PyJWTError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired access token",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc


def get_security_manager(request: Request) -> SecurityManager:
    manager = getattr(request.app.state, "security", None)
    if manager is None:
        raise RuntimeError("SecurityManager not initialized on app.state")
    return manager


async def get_current_principal(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_BEARER_SCHEME),
    security: SecurityManager = Depends(get_security_manager),
) -> AuthenticatedPrincipal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    principal = security.decode_access_token(credentials.credentials)
    if await security.revocation_store.is_jti_revoked(principal.jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked",
            headers={"WWW-Authenticate": "Bearer"},
        )
    request.state.user_id = str(principal.user_id)
    return principal


def require_roles(*allowed_roles: str):
    allowed = frozenset(allowed_roles)

    async def _dependency(
        principal: AuthenticatedPrincipal = Depends(get_current_principal),
    ) -> AuthenticatedPrincipal:
        if principal.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action",
            )
        return principal

    return _dependency
