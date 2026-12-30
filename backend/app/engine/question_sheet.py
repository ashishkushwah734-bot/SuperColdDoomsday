"""
FILE: backend/app/engine/question_sheet.py
MODULE / OWNER BRANCH: feat/reconciliation-engine
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Transforms verified reconciliation findings into a calm, polite, low-liability Billing
Desk Question Sheet (top 3-5 highest-confidence items) free of accusatory language.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Rank confidence-gated findings by financial impact and evidence strength, cap primary counter sheet to top 3-5 actionable questions (while keeping full detail accessible), format respectful billing-desk phrasing citing exact page/line references, and run a strict banned-word sanitizer blocking fraud/scam/illegal/overcharged terms.
- Inputs: Filtered, deduplicated AuditFinding list and AuditMetadata (facility context, total parsed bill amount).
- Outputs: QuestionSheetResponse containing ranked PoliteQuestion items, evidence BBox references, total INR under clarification, and mandatory low-liability disclaimer footer.
- Collaborators (Upstream / Downstream): backend/app/engine/reconciler.py, backend/app/schemas/audit.py, frontend/src/components/QuestionSheetExport.tsx, AGENT_WORKFLOW_RULES.md.
- Edge Cases & Failure Behavior: Raise or auto-rewrite any template string if the banned-word filter detects forbidden legal/medical accusations; return a positive reassuring summary when 0 findings pass the confidence gate.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify banned-word sanitizer rejects or blocks terms like "fraud", "scam", "illegal", and "overcharged".
- Verify NPPA ceiling questions explicitly ask for batch/MRP breakup and GST clarification rather than alleging illegality.
- Verify clean bills with zero gated findings emit a reassuring zero-discrepancy QuestionSheetResponse.
"""
