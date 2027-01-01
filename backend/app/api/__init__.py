from fastapi import APIRouter

from backend.app.api.routes import audits_router, auth_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth_router)
api_v1_router.include_router(audits_router)

__all__ = ["api_v1_router"]
