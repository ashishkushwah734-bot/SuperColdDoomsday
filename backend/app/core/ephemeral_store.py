"""
FILE: backend/app/core/ephemeral_store.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Implements the DPDP Act 2023 RAM-only ephemeral audit store with 15-minute automatic
TTL expiration, incremental page progress tracking, and instant caregiver purge.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Hold in-memory AuditSessionState objects (session status, per-page progress, ephemeral masked image buffers/crops if needed, AuditReportResponse, created_at, expires_at) guarded by an asyncio.Lock, run a periodic background sweeper purging expired sessions every EPHEMERAL_CLEANUP_INTERVAL_SECONDS, and support immediate delete_session calls.
- Inputs: Session creation packets, incremental page completion updates from gemini_extractor.py, read requests from audits.py, and manual DELETE requests.
- Outputs: Ephemeral session snapshots, remaining ttl_seconds_remaining metadata, and verified memory deletion (explicitly clearing bytearrays/references).
- Collaborators (Upstream / Downstream): backend/app/core/config.py, backend/app/api/routes/audits.py, backend/app/ai/gemini_extractor.py, backend/app/main.py.
- Edge Cases & Failure Behavior: Return None / SessionExpiredError once expires_at has passed even before the background sweep runs; enforce MAX_UPLOAD_PAGES and memory bounds cleanly; guarantee zero disk/SQLite persistence of raw images.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify created session auto-expires and becomes inaccessible immediately once TTL elapses.
- Verify background sweeper clears expired session bytes and report payloads from internal dict.
- Verify manual delete_session removes session immediately and subsequent lookups raise SessionNotFound/Expired.
"""
