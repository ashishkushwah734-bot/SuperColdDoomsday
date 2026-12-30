/**
 * FILE: frontend/src/components/FindingCard.tsx
 * MODULE / OWNER BRANCH: feat/frontend-ui
 * STATUS: Blueprint Only (No executable code yet)
 *
 * PURPOSE:
 * Presents an individual billing contradiction, deterministic math discrepancy, or
 * NPPA/CGHS reference item in calm, non-accusatory, caregiver-friendly language.
 *
 * ROLE & BEHAVIOR IN THE PROJECT:
 * - Responsibilities: Display category badge (Arithmetic, Temporal Ward/Device Sync, Lab Unbundling, NPPA Statutory Check, CGHS Advisory Reference), cited page/line numbers, Decimal INR delta, polite billing-desk question, and "Inspect Evidence Crop" action.
 * - Inputs: AuditFinding object from AuditReportResponse, isSelected boolean, and onSelectEvidence callback.
 * - Outputs: Accessible interactive card highlighting evidence focus and distinguishing statutory NPPA checks from advisory CGHS context.
 * - Collaborators (Upstream / Downstream): frontend/src/app/audit/[sessionId]/page.tsx, frontend/src/components/BBoxViewer.tsx, frontend/src/types/audit.ts.
 * - Edge Cases & Failure Behavior: Explicitly display advisory disclaimer badge on CGHS comparison cards and never render inflammatory terms even if unexpected strings arrive in payloads.
 *
 * PLANNED TEST COVERAGE (Must pass before any future push):
 * - Verify NPPA statutory card renders GST/batch verification reminder whereas CGHS card renders advisory baseline tag.
 * - Verify clicking "Inspect Evidence Crop" triggers onSelectEvidence with exact page & BBox reference.
 * - Verify deterministic INR delta strings render cleanly with Indian rupee formatting.
 */
