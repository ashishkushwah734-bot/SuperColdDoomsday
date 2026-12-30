"""
FILE: backend/app/schemas/__init__.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Marks backend/app/schemas as the central Pydantic v2 contract package shared across
Gemini structured extraction, deterministic reconciliation, API routes, and Next.js types.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Re-export canonical extraction and audit report Pydantic v2 models.
- Inputs: JSON payloads from Gemini 2.5 Flash and FastAPI HTTP request/response bodies.
- Outputs: Shared validated data models imported across cv, ai, engine, db, and api layers.
- Collaborators (Upstream / Downstream): backend/app/schemas/extraction.py, backend/app/schemas/audit.py, frontend/src/types/audit.ts.
- Edge Cases & Failure Behavior: Enforce strict schema versioning and field constraints so Gemini outputs cannot silently inject malformed types.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify all schema models export JSON Schema cleanly for Gemini response_schema consumption.
- Verify serialized sample audit fixtures round-trip identically through model_validate_json.
- Verify monetary decimal string serializers preserve exact two-decimal precision without float drift.
"""
