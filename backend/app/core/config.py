"""
FILE: backend/app/core/config.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Defines strongly typed Pydantic Settings for Gemini 2.5 Flash concurrency/timeouts,
OpenCV confidence gates, SQLite tariff paths, CORS, and 15-minute DPDP RAM TTLs.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Load and validate .env / process environment variables with safe defaults for local development and strict validation for production deployments.
- Inputs: Environment variables defined in .env.example (GEMINI_API_KEY, EPHEMERAL_TTL_SECONDS, MIN_OCR_BLUR_LAPLACIAN_SCORE, TARIFF_SQLITE_PATH, RAPIDFUZZ_MATCH_THRESHOLD, etc.).
- Outputs: Cached immutable Settings object consumed across CV, AI, engine, DB, and FastAPI routes.
- Collaborators (Upstream / Downstream): .env.example, backend/app/main.py, backend/app/core/ephemeral_store.py, backend/app/cv/preprocessor.py, backend/app/ai/gemini_extractor.py, backend/app/db/tariff_store.py.
- Edge Cases & Failure Behavior: Reject non-positive TTLs or out-of-range confidence thresholds at startup; avoid logging or exposing GEMINI_API_KEY in repr/errors.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify default settings match documented 900s TTL, 2-page chunk size, and threshold defaults.
- Verify invalid thresholds (e.g., confidence > 1.0 or TTL <= 0) raise Pydantic ValidationError.
- Verify GEMINI_API_KEY uses SecretStr so string dumps never expose raw secrets.
"""
