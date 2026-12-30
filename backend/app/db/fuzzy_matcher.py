"""
FILE: backend/app/db/fuzzy_matcher.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Matches messy nursing-home bill descriptions against SQLite NPPA and CGHS tariffs using
RapidFuzz while strictly separating hard NPPA ceiling alerts from advisory CGHS checks.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Preprocess/normalize bill text (expanding abbreviations, stripping batch/dosage noise), run RapidFuzz token_set_ratio/WRatio above RAPIDFUZZ_MATCH_THRESHOLD, enforce salt/device compatibility guards so non-scheduled brands are never misclassified as NPPA capped items, and compare billed unit rate (accounting for GST) against statutory NPPA ceilings or advisory CGHS baselines.
- Inputs: Normalized BillLineItem records, FacilityContext, TariffStore reference rows, and match score threshold.
- Outputs: TariffComparisonResult list tagged explicitly as STATUTORY_NPPA_CHECK or ADVISORY_CGHS_REFERENCE with match confidence and polite verification metadata.
- Collaborators (Upstream / Downstream): backend/app/db/tariff_store.py, backend/app/engine/reconciler.py, backend/app/schemas/audit.py, backend/app/core/config.py.
- Edge Cases & Failure Behavior: Reject ambiguous matches below threshold (default 82) or mismatched unit types (e.g., pack vs single tablet); never emit a statutory NPPA alert on an ambiguous drug match—downgrade to soft clarification or suppress to prevent false positives.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify noisy string "DES CORONARY STENT XIENCE" matches DES NPPA ceiling and flags if unit price exceeds ₹39,186.03 + GST.
- Verify non-scheduled consumable or ambiguous brand string below score threshold produces ZERO false NPPA ceiling flags.
- Verify CGHS procedure match emits ADVISORY_CGHS_REFERENCE tag only (never statutory violation).
"""
