"""
FILE: backend/app/api/routes/audits.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Implements the core REST API endpoints for creating an ephemeral hospital bill audit,
polling incremental progress, fetching BBox reports/Question Sheets, and manual purge.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Implement POST /api/v1/audits (validate DPDP consent, page count <= MAX_UPLOAD_PAGES, file MIME/size <= MAX_PAGE_SIZE_MB, create RAM session, launch async pipeline task), GET /api/v1/audits/{session_id}/status, GET /api/v1/audits/{session_id}/report, GET /api/v1/audits/{session_id}/question-sheet, and DELETE /api/v1/audits/{session_id}.
- Inputs: Multipart FormData (bill_pages, discharge_pages, dpdp_consent_accepted, optional facility_context JSON, optional redaction_boxes JSON) and path param session_id.
- Outputs: HTTP 202 AuditSessionCreated, AuditStatusResponse, AuditReportResponse, QuestionSheetResponse, and HTTP 200/204 manual purge confirmation.
- Collaborators (Upstream / Downstream): frontend/src/lib/apiClient.ts, backend/app/core/ephemeral_store.py, backend/app/cv/preprocessor.py, backend/app/cv/pii_masker.py, backend/app/ai/gemini_extractor.py, backend/app/engine/reconciler.py, backend/app/schemas/audit.py.
- Edge Cases & Failure Behavior: Reject requests with dpdp_consent_accepted=false (HTTP 400); reject oversized payloads (HTTP 413); return HTTP 410 Gone when a session expired via 15-minute DPDP TTL; guarantee async task exceptions mark session failed cleanly without leaking stack traces or PII.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify POST /api/v1/audits rejects missing DPDP consent (400) and >20 pages (422/413).
- Verify polling GET /status returns incremental page progress and final GET /report returns AuditReportResponse.
- Verify DELETE /api/v1/audits/{session_id} immediately purges session so subsequent GET returns HTTP 404/410.
"""
