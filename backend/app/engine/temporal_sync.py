"""
FILE: backend/app/engine/temporal_sync.py
MODULE / OWNER BRANCH: feat/reconciliation-engine
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Reconciles dated hospital billing rows against the clinical discharge-summary timeline
to detect post-transfer ICU carryovers, post-removal device rent, and out-of-window charges.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Normalize clinical milestones (admission_ts, icu_in_ts, icu_out_ts, ward_transfer_ts, ventilator_off_ts, catheter_removal_ts, discharge_ts) and compare each dated bill row to detect ICU bed charges after ward transfer, equipment rent after documented removal, or room charges after discharge time (respecting standard hospital 24-hour/grace-hour billing cutoffs).
- Inputs: ClinicalTimeline from discharge summary extraction and dated BillLineItem records.
- Outputs: List of cross-document temporal AuditFinding candidates pairing the bill row BBox with the contradicting discharge-summary sentence BBox.
- Collaborators (Upstream / Downstream): backend/app/schemas/extraction.py, backend/app/schemas/audit.py, backend/app/engine/reconciler.py.
- Edge Cases & Failure Behavior: Account for standard Indian hospital noon/24-hour checkout grace periods and partial-day ICU transfer day overlap (do not flag transfer-day split unless both full ICU + full General Ward bed are billed for the exact same post-transfer calendar days); suppress rule when discharge dates are missing or low-confidence.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify ICU bed billed on Days 4-5 after Day 3 ward transfer triggers dual-evidence AuditFinding with both BBoxes.
- Verify transfer-day overlap (Day 3 ICU -> Ward shift) does not false-flag a single transition day.
- Verify ventilator/monitor rent billed 2 days after documented extubation/removal timestamp flags cleanly.
"""
