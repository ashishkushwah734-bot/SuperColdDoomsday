from backend.app.api.routes.audits import router as audits_router
from backend.app.api.routes.auth import router as auth_router
from backend.app.api.routes.health import router as health_router

__all__ = ["audits_router", "auth_router", "health_router"]
