"""
FILE: backend/app/api/routes/__init__.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Marks backend/app/api/routes as a Python package exporting individual FastAPI route modules.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Expose health_router and audits_router for aggregation in backend/app/api/__init__.py.
- Inputs: Route definitions inside health.py and audits.py.
- Outputs: Re-exported FastAPI APIRouter instances.
- Collaborators (Upstream / Downstream): backend/app/api/__init__.py, backend/app/api/routes/health.py, backend/app/api/routes/audits.py.
- Edge Cases & Failure Behavior: Keep router initialization stateless until app lifespan startup executes.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify health_router and audits_router expose valid FastAPI APIRouter objects.
- Verify route modules import cleanly inside FastAPI TestClient harness.
- Verify no routes trigger Gemini or SQLite writes during module import.
"""
