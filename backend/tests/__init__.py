"""
FILE: backend/tests/__init__.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Marks backend/tests as a Python test package containing modular pytest suites across
CV/AI extraction, deterministic engine, tariff DB, FastAPI routes, and synthetic evals.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Support clean relative test fixture imports and shared test suite organization.
- Inputs: Pytest runner invocations from repo root or CI workflows.
- Outputs: Package namespace for automated tests.
- Collaborators (Upstream / Downstream): .github/workflows/ci.yml, backend/PACKAGE_PLAN.md, backend/tests/*.py.
- Edge Cases & Failure Behavior: Ensure zero live Gemini API keys or real patient files are required to run pytest offline.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify pytest discovers all test_*.py modules cleanly.
- Verify offline mock fixtures require zero network access.
- Verify test suite leaves zero temporary SQLite or image artifacts behind in working directory.
"""
