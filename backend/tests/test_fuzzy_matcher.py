"""
FILE: backend/tests/test_fuzzy_matcher.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Unit test blueprint verifying RapidFuzz tariff matching precision, GST-aware NPPA
ceiling checks, and strict separation between statutory NPPA and advisory CGHS items.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Test backend/app/db/fuzzy_matcher.py against messy nursing-home bill lines, abbreviations, non-scheduled consumables, and boundary similarity scores.
- Inputs: Synthetic BillLineItem descriptions and seeded SQLite TariffStore fixture.
- Outputs: Pytest assertions verifying match accuracy, score thresholding, and advisory vs statutory tagging.
- Collaborators (Upstream / Downstream): backend/app/db/fuzzy_matcher.py, backend/app/db/tariff_store.py.
- Edge Cases & Failure Behavior: Verify unrelated drugs or borderline similarity (< RAPIDFUZZ_MATCH_THRESHOLD) never falsely trigger NPPA statutory alerts.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify noisy coronary stent description matches NPPA DES ceiling and calculates GST-adjusted headroom cleanly.
- Verify non-scheduled drug sharing partial substring with a DPCO drug does not trigger false NPPA alert.
- Verify CGHS surgical line matches carry ADVISORY_CGHS_REFERENCE flag and never statutory violation language.
"""
