from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import text

router = APIRouter(tags=["health"])


@router.get("/health/live")
async def liveness() -> dict[str, str]:
    return {"status": "alive"}


@router.get("/health/ready")
async def readiness(request: Request):
    db_ok = False
    redis_ok = True
    storage_ok = True
    tariff_loaded = False

    try:
        async with request.app.state.db.session_factory() as session:
            await session.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False

    settings = getattr(request.app.state, "settings", None)
    redis_client = getattr(request.app.state, "redis", None)
    if settings and (settings.queue_backend == "arq" or redis_client is not None):
        try:
            redis_ok = bool(redis_client is not None and await redis_client.ping())
        except Exception:
            redis_ok = False

    storage = getattr(request.app.state, "storage", None)
    if settings and settings.storage_backend in {"s3", "supabase"} and storage is not None:
        storage_ok = await storage.verify_connectivity()

    tariff_index = getattr(request.app.state, "tariff_index", None)
    if tariff_index is not None and len(tariff_index.nppa_records) > 0:
        tariff_loaded = True

    if db_ok and redis_ok and storage_ok and tariff_loaded:
        return {
            "status": "ready",
            "db": "ok",
            "redis": "ok" if redis_client is not None else "memory",
            "storage": (
                "ok"
                if settings and settings.storage_backend in {"s3", "supabase"}
                else "local_memory"
            ),
            "deploy_profile": settings.deploy_profile if settings else "enterprise",
            "nppa_items": len(tariff_index.nppa_records),
            "cghs_items": len(tariff_index.cghs_records),
        }
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "status": "degraded",
            "db": db_ok,
            "redis": redis_ok,
            "storage": storage_ok,
            "tariff_loaded": tariff_loaded,
        },
    )


@router.get("/api/v1/health")
async def api_health(request: Request):
    return await readiness(request)
