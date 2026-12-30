"""
FILE: backend/app/engine/unbundling_rules.py
MODULE / OWNER BRANCH: feat/reconciliation-engine
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Detects unbundled diagnostic sub-tests billed alongside parent panels and decodes
Indian nursing-home shorthand codes (CSSD, RMO, OT) using a curated clinical ontology.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Normalize bill descriptions via the shorthand alias table, detect parent-child lab panel overlaps on the same service date (e.g., CBC subsuming Hb/TLC/DLC/Platelets; LFT subsuming SGOT/SGPT/Bilirubin; RFT/KFT subsuming Urea/Creatinine), and flag potentially unbundled routine ward consumables when a bundled package/room charge already specifies inclusivity.
- Inputs: Normalized BillLineItem records and Indian hospital abbreviation/panel hierarchy definitions from backend/app/db/tariff_store.py.
- Outputs: List of unbundling AuditFinding candidates and human-readable shorthand explanations for caregiver clarity.
- Collaborators (Upstream / Downstream): backend/app/db/tariff_store.py, backend/app/schemas/audit.py, backend/app/engine/reconciler.py.
- Edge Cases & Failure Behavior: Do not flag serial/repeat daily monitoring tests on different dates (e.g., Day 1 CBC and Day 3 standalone Hb re-check); require same-date or same-order-window co-occurrence to prevent false positives.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify same-day CBC + standalone Hemoglobin (Hb) triggers polite unbundling clarification question.
- Verify Day 1 CBC and Day 3 standalone Hb on distinct dates does NOT trigger a false-positive unbundling flag.
- Verify cryptic codes (CSSD, RMO, OT) map to plain-language caregiver explanations alongside panel checks.
"""
