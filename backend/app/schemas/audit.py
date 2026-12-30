"""
FILE: backend/app/schemas/audit.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Defines Pydantic v2 API request/response contracts for audit creation, incremental
page status, AuditFinding evidence models, tariff matches, and QuestionSheetResponse.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Specify FacilityContext (city_tier X/Y/Z, is_nabh, ward_category), AuditSessionCreated, AuditStatusResponse (per-page statuses, progress_pct, ttl_seconds_remaining), EvidenceRef (doc_role, page_index, line_index, bbox, excerpt), AuditFinding (category, impact_inr_str, confidence, is_statutory_nppa, is_advisory_cghs, polite_question), QuestionSheetResponse, and AuditReportResponse.
- Inputs: Deterministic engine outputs and FastAPI endpoint parameters.
- Outputs: OpenAPI-documented JSON schemas consumed directly by frontend/src/types/audit.ts.
- Collaborators (Upstream / Downstream): backend/app/api/routes/audits.py, backend/app/engine/reconciler.py, backend/app/engine/question_sheet.py, backend/app/db/fuzzy_matcher.py, frontend/src/types/audit.ts.
- Edge Cases & Failure Behavior: Serialize monetary impact values strictly as strings (e.g., "1250.00") to avoid IEEE-754 float mismatch in TypeScript; include mandatory disclaimer strings on every QuestionSheetResponse.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify AuditReportResponse serializes Decimal-backed monetary strings consistently.
- Verify AuditStatusResponse enforces valid enum transitions (queued -> preprocessing -> extracting -> reconciling -> completed / failed).
- Verify QuestionSheetResponse requires non-empty low-liability disclaimer metadata.
"""
