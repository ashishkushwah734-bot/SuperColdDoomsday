"""
FILE: backend/app/main.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Configures the FastAPI application instance, CORS middleware for the Next.js frontend,
lifespan hooks for the DPDP 15-minute TTL RAM sweeper, and read-only SQLite tariff DB binding.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Instantiate FastAPI with OpenAPI metadata, configure CORSMiddleware using CORS_ALLOWED_ORIGINS, initialize EphemeralAuditStore background TTL cleanup task in lifespan startup/shutdown, mount /api/v1 router, and register sanitized global exception handlers.
- Inputs: Settings from backend/app/core/config.py and mounted routers from backend/app/api/__init__.py.
- Outputs: ASGI app entrypoint targeted by uvicorn backend.app.main:app.
- Collaborators (Upstream / Downstream): backend/app/core/config.py, backend/app/core/ephemeral_store.py, backend/app/db/tariff_store.py, backend/app/api/__init__.py.
- Edge Cases & Failure Behavior: Cancel ephemeral TTL sweeper gracefully on SIGTERM/shutdown; prevent raw request bodies or patient strings from ever appearing in uvicorn/FastAPI error logs.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify FastAPI lifespan starts and cancels the ephemeral TTL sweeper cleanly inside TestClient.
- Verify CORS headers allow configured localhost:3000 origin and reject disallowed origins.
- Verify unhandled exception handler returns sanitized JSON 500 without leaking raw upload payloads.
"""
