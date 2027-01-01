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
    tariff_loaded = False
    try:
        async with request.app.state.db.session_factory() as session:
            await session.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False

    tariff_index = getattr(request.app.state, "tariff_index", None)
    if tariff_index is not None and len(tariff_index.nppa_records) > 0:
        tariff_loaded = True

    if db_ok and tariff_loaded:
        return {
            "status": "ready",
            "db": "ok",
            "nppa_items": len(tariff_index.nppa_records),
            "cghs_items": len(tariff_index.cghs_records),
        }
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"status": "degraded", "db": db_ok, "tariff_loaded": tariff_loaded},
    )


@router.get("/api/v1/health")
async def api_health(request: Request):
    return await readiness(request)
