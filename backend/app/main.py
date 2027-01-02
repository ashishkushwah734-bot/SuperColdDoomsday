import asyncio
import hmac
import logging
import time
from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from arq import create_pool
from arq.connections import RedisSettings
from backend.app.api import api_v1_router
from backend.app.api.routes.health import router as health_router
from backend.app.core.config import Settings, get_settings
from backend.app.core.ephemeral_store import EphemeralAuditStore
from backend.app.core.metrics import (
    HTTP_REQUEST_LATENCY_SECONDS,
    HTTP_REQUESTS_TOTAL,
    RATE_LIMIT_REJECTIONS_TOTAL,
    metrics_response,
)
from backend.app.core.middleware import RequestContextAndSecurityMiddleware
from backend.app.core.rate_limit import (
    InMemorySlidingWindowLimiter,
    RedisLuaRateLimiter,
    enforce_rate_limit,
)
from backend.app.core.security import (
    InMemoryRevocationStore,
    RedisRevocationStore,
    SecurityManager,
)
from backend.app.core.storage import build_storage_backend
from backend.app.db.seed_tariffs import seed_tariff_tables
from backend.app.db.session import DatabaseManager
from backend.app.db.tariff_store import TariffIndex
from backend.app.workers.pipeline import build_queue_broker
from backend.app.workers.retention import hourly_retention_loop
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

logging.basicConfig(level=logging.INFO, format="%(message)s")


def _build_arq_redis_settings(redis_url: str) -> RedisSettings:
    cfg = RedisSettings.from_dsn(redis_url)
    cfg.conn_timeout = 10
    cfg.conn_retries = 5
    return cfg


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db_manager = DatabaseManager(cfg)
        if cfg.app_env != "production":
            await db_manager.create_tables()

        async with db_manager.session_factory() as session:
            if cfg.app_env != "production":
                await seed_tariff_tables(session)
            tariff_index = await TariffIndex.load_from_db(session)

        storage = build_storage_backend(cfg)
        if cfg.app_env != "production":
            await storage.ensure_bucket()

        redis_client = None
        arq_pool = None
        use_redis = bool(cfg.redis_url) and (
            cfg.queue_backend == "arq" or cfg.deploy_profile == "free_single_node"
        )
        if use_redis:
            redis_client = aioredis.from_url(
                cfg.redis_url,
                decode_responses=False,
                socket_keepalive=True,
                health_check_interval=30,
                retry_on_timeout=True,
            )
            if cfg.deploy_profile == "enterprise" and cfg.queue_backend == "arq":
                arq_pool = await create_pool(_build_arq_redis_settings(cfg.redis_url))
            revocation_store = RedisRevocationStore(redis_client)
            rate_limiter = RedisLuaRateLimiter(redis_client)
        else:
            revocation_store = InMemoryRevocationStore()
            rate_limiter = InMemorySlidingWindowLimiter()

        event_hub = EphemeralAuditStore(ttl_seconds=cfg.ephemeral_ttl_seconds)
        security = SecurityManager(settings=cfg, revocation_store=revocation_store)
        broker = build_queue_broker(
            settings=cfg,
            db_manager=db_manager,
            storage=storage,
            tariff_index=tariff_index,
            event_hub=event_hub,
            redis_client=redis_client,
            arq_pool=arq_pool,
        )
        start_fn = getattr(broker, "start", None)
        if callable(start_fn):
            await start_fn()

        retention_task: asyncio.Task[None] | None = None
        if cfg.deploy_profile == "free_single_node":
            retention_task = asyncio.create_task(
                hourly_retention_loop(db_manager, storage, cfg.artifact_ttl_hours)
            )

        app.state.settings = cfg
        app.state.db = db_manager
        app.state.redis = redis_client
        app.state.tariff_index = tariff_index
        app.state.storage = storage
        app.state.security = security
        app.state.rate_limiter = rate_limiter
        app.state.event_hub = event_hub
        app.state.broker = broker
        app.state.retention_task = retention_task

        yield

        if retention_task is not None:
            retention_task.cancel()
            try:
                await retention_task
            except asyncio.CancelledError:
                pass
        await broker.close()
        if redis_client is not None and arq_pool is None:
            await redis_client.aclose()
        await db_manager.dispose()

    is_prod = cfg.app_env == "production"
    app = FastAPI(
        title=cfg.app_name,
        version="1.0.0",
        docs_url=None if is_prod else "/api/docs",
        redoc_url=None,
        openapi_url=None if is_prod else "/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"],
    )
    app.add_middleware(RequestContextAndSecurityMiddleware)

    @app.middleware("http")
    async def global_metrics_and_ip_rate_limit(request: Request, call_next):
        started = time.perf_counter()
        if not request.url.path.startswith("/health") and request.url.path != "/metrics":
            try:
                await enforce_rate_limit(
                    request,
                    scope="ip",
                    limit=cfg.rate_limit_per_ip_per_min,
                )
            except Exception as exc:
                if getattr(exc, "status_code", None) == 429:
                    RATE_LIMIT_REJECTIONS_TOTAL.labels(scope="ip").inc()
                    return JSONResponse(
                        status_code=429,
                        content={"detail": getattr(exc, "detail", "Too many requests")},
                        headers=getattr(exc, "headers", {}),
                    )
                raise

        response = await call_next(request)
        route = request.scope.get("route")
        path_template = getattr(route, "path", request.url.path)
        elapsed = time.perf_counter() - started
        HTTP_REQUESTS_TOTAL.labels(
            method=request.method,
            path_template=path_template,
            status_code=str(response.status_code),
        ).inc()
        HTTP_REQUEST_LATENCY_SECONDS.labels(
            method=request.method,
            path_template=path_template,
        ).observe(elapsed)
        return response

    @app.get("/metrics", include_in_schema=False)
    async def metrics(request: Request):
        raw_token = cfg.metrics_auth_token
        expected_token = (
            raw_token.get_secret_value()
            if hasattr(raw_token, "get_secret_value")
            else str(raw_token)
        ).strip()
        if expected_token:
            auth_header = request.headers.get("authorization", "")
            prefix = "Bearer "
            provided = auth_header[len(prefix) :].strip() if auth_header.startswith(prefix) else ""
            if not provided or not hmac.compare_digest(provided, expected_token):
                return JSONResponse(status_code=403, content={"detail": "Forbidden"})
        elif cfg.app_env == "production":
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        return metrics_response()

    app.include_router(health_router)
    app.include_router(api_v1_router)

    return app


app = create_app()
