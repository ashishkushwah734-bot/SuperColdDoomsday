/**
 * FILE: frontend/src/lib/apiClient.ts
 * MODULE / OWNER BRANCH: feat/frontend-ui
 * STATUS: Blueprint Only (No executable code yet)
 *
 * PURPOSE:
 * Centralizes typed HTTP communication between the Next.js frontend and the FastAPI
 * backend REST routes with timeout handling and exponential-backoff retries.
 *
 * ROLE & BEHAVIOR IN THE PROJECT:
 * - Responsibilities: Implement createAuditSession (multipart upload of bill + discharge photos + facility context), getAuditStatus, getAuditReport, getQuestionSheet, and triggerSessionPurge (DELETE).
 * - Inputs: NEXT_PUBLIC_API_BASE_URL, FormData containing compressed/masked image Blobs, sessionId strings, and AbortSignal cancellation tokens.
 * - Outputs: Strongly typed Promises resolving to AuditSessionCreated, AuditStatusResponse, AuditReportResponse, QuestionSheetResponse, or PurgeConfirmation.
 * - Collaborators (Upstream / Downstream): frontend/src/types/audit.ts, frontend/src/hooks/useAuditSession.ts, backend/app/api/routes/audits.py, .env.example.
 * - Edge Cases & Failure Behavior: Map HTTP 404/410 to a dedicated SessionExpiredError, handle 413 payload-too-large errors cleanly, and retry transient 502/503/network drops safely for idempotent GET polls.
 *
 * PLANNED TEST COVERAGE (Must pass before any future push):
 * - Mock fetch to verify multipart field names match backend FastAPI UploadFile parameters.
 * - Verify HTTP 410/404 maps to typed SessionExpiredError for DPDP TTL handling.
 * - Verify AbortSignal cancels in-flight status polling cleanly on component unmount.
 */
