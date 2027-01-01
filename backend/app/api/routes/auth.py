import asyncio
import secrets
import time
import uuid
from datetime import UTC, datetime, timedelta

from backend.app.core.security import (
    AuthenticatedPrincipal,
    SecurityManager,
    get_current_principal,
    get_security_manager,
)
from backend.app.db.models import RefreshToken, User
from backend.app.schemas.auth import (
    AuthTokenResponse,
    LoginRequest,
    RegisterRequest,
    UserProfileResponse,
)
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE_NAME = "medrecon_refresh_token"


async def get_session(request: Request):
    db_manager = request.app.state.db
    async with db_manager.session_factory() as session:
        yield session


def _set_refresh_cookie(
    response: Response,
    request: Request,
    raw_token: str,
    security: SecurityManager,
) -> None:
    samesite = security.settings.cookie_samesite
    is_https = (
        request.url.scheme == "https"
        or security.settings.app_env == "production"
        or samesite == "none"
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_token,
        max_age=security.settings.jwt_refresh_ttl_seconds,
        httponly=True,
        secure=is_https,
        samesite=samesite,
        path="/api/v1/auth",
    )


async def _issue_session_tokens(
    db: AsyncSession,
    user: User,
    security: SecurityManager,
    response: Response,
    request: Request,
    family_id: uuid.UUID | None = None,
) -> AuthTokenResponse:
    access_token, expires_in = security.create_access_token(user.id, user.email, user.role)
    raw_refresh, token_hash = security.generate_refresh_token()
    now = datetime.now(UTC)
    refresh_row = RefreshToken(
        user_id=user.id,
        token_hash=token_hash,
        family_id=family_id or uuid.uuid4(),
        expires_at=now + timedelta(seconds=security.settings.jwt_refresh_ttl_seconds),
    )
    db.add(refresh_row)
    await db.commit()
    _set_refresh_cookie(response, request, raw_refresh, security)
    return AuthTokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserProfileResponse(user_id=user.id, email=user.email, role=user.role),  # type: ignore[arg-type]
    )


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_session),
    security: SecurityManager = Depends(get_security_manager),
) -> AuthTokenResponse:
    normalized_email = payload.email.strip().lower()
    existing = await db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )
    password_hash = await asyncio.to_thread(security.hash_password, payload.password)
    user = User(email=normalized_email, password_hash=password_hash, role="user", is_active=True)
    db.add(user)
    await db.flush()
    return await _issue_session_tokens(db, user, security, response, request)


@router.post("/guest", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
async def create_guest_session(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_session),
    security: SecurityManager = Depends(get_security_manager),
) -> AuthTokenResponse:
    """Issues a short-lived user account backed by real Ed25519 tokens for zero-friction counter scans."""
    guest_email = f"guest-{uuid.uuid4().hex[:16]}@ephemeral.medrecon.in"
    random_pw = secrets.token_urlsafe(32)
    password_hash = await asyncio.to_thread(security.hash_password, random_pw)
    user = User(email=guest_email, password_hash=password_hash, role="user", is_active=True)
    db.add(user)
    await db.flush()
    return await _issue_session_tokens(db, user, security, response, request)


@router.post("/login", response_model=AuthTokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_session),
    security: SecurityManager = Depends(get_security_manager),
) -> AuthTokenResponse:
    normalized_email = payload.email.strip().lower()
    user = await db.scalar(select(User).where(User.email == normalized_email))
    if user is None:
        # Constant-work mitigation against email enumeration timing leaks.
        await asyncio.to_thread(security.hash_password, payload.password)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    valid = await asyncio.to_thread(security.verify_password, payload.password, user.password_hash)
    if not valid or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    return await _issue_session_tokens(db, user, security, response, request)


@router.post("/refresh", response_model=AuthTokenResponse)
async def refresh_session(
    request: Request,
    response: Response,
    refresh_cookie: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: AsyncSession = Depends(get_session),
    security: SecurityManager = Depends(get_security_manager),
) -> AuthTokenResponse:
    if not refresh_cookie:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token cookie missing",
        )
    token_hash = security.hash_refresh_token(refresh_cookie)
    row = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    now = datetime.now(UTC)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        )

    if row.revoked_at is not None:
        # Replay of a rotated token revokes the entire token family immediately.
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == row.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        await db.commit()
        response.delete_cookie(REFRESH_COOKIE_NAME, path="/api/v1/auth")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected; session revoked",
        )

    expires_at = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired"
        )

    user = await db.scalar(select(User).where(User.id == row.user_id))
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive")

    row.revoked_at = now
    await db.flush()
    return await _issue_session_tokens(
        db, user, security, response, request, family_id=row.family_id
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    refresh_cookie: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_session),
    security: SecurityManager = Depends(get_security_manager),
) -> None:
    remaining = max(1, principal.exp - int(time.time()))
    await security.revocation_store.revoke_jti(principal.jti, remaining)
    if refresh_cookie:
        token_hash = security.hash_refresh_token(refresh_cookie)
        row = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
        if row is not None and row.revoked_at is None:
            now = datetime.now(UTC)
            await db.execute(
                update(RefreshToken)
                .where(RefreshToken.family_id == row.family_id, RefreshToken.revoked_at.is_(None))
                .values(revoked_at=now)
            )
            await db.commit()
    response.delete_cookie(REFRESH_COOKIE_NAME, path="/api/v1/auth")


@router.get("/me", response_model=UserProfileResponse)
async def read_profile(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
) -> UserProfileResponse:
    return UserProfileResponse(
        user_id=principal.user_id,
        email=principal.email,
        role=principal.role,  # type: ignore[arg-type]
    )
