/**
 * FILE: frontend/src/types/audit.ts
 * MODULE / OWNER BRANCH: feat/frontend-ui
 * STATUS: Blueprint Only (No executable code yet)
 *
 * PURPOSE:
 * Defines strict TypeScript interfaces and union types mirroring the backend Pydantic v2
 * schemas for page uploads, [0, 1000] 2D bounding boxes, findings, and Question Sheets.
 *
 * ROLE & BEHAVIOR IN THE PROJECT:
 * - Responsibilities: Serve as the single frontend source of truth for REST API payloads, client queue items, BBox coordinates ([ymin, xmin, ymax, xmax]), and finding severity/category enums.
 * - Inputs: Synchronized manually via PR contract reviews with backend/app/schemas/extraction.py and backend/app/schemas/audit.py.
 * - Outputs: Compile-time TypeScript types imported across components, hooks, libs, and Vitest specs.
 * - Collaborators (Upstream / Downstream): backend/app/schemas/extraction.py, backend/app/schemas/audit.py, frontend/src/lib/apiClient.ts, frontend/src/components/BBoxViewer.tsx, frontend/src/components/FindingCard.tsx.
 * - Edge Cases & Failure Behavior: Enforce string-serialized monetary amounts (matching Python Decimal strings to prevent IEEE-754 float precision drift) and constrain BBox tuples to 4 numbers in [0, 1000].
 *
 * PLANNED TEST COVERAGE (Must pass before any future push):
 * - Typecheck passes with tsc --noEmit --strict across all frontend consumers.
 * - Contract fixture test validates sample backend JSON deserializes cleanly into AuditReportResponse.
 * - Monetary fields typed strictly as decimal strings rather than JS floats.
 */
