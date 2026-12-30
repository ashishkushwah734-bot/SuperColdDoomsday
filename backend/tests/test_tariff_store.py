"""
FILE: backend/tests/test_tariff_store.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Unit test blueprint verifying SQLite schema creation, NPPA/CGHS idempotent seeding,
tier/NABH/ward Decimal rate adjustments, and read-only query concurrency.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Validate backend/app/db/schema.sql, seed_tariffs.py, and tariff_store.py in isolated temporary SQLite databases.
- Inputs: Seed fixture datasets and FacilityContext permutations (Tier X/Y/Z, NABH vs Non-NABH, Ward categories).
- Outputs: Pytest assertions verifying exact paise/Decimal conversions and shorthand lookup accuracy.
- Collaborators (Upstream / Downstream): backend/app/db/schema.sql, backend/app/db/seed_tariffs.py, backend/app/db/tariff_store.py.
- Edge Cases & Failure Behavior: Verify missing DB path triggers explicit DatabaseNotSeededError rather than auto-creating an empty unusable DB.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify NPPA BMS (₹10,762.15) and DES (₹39,186.03) stent caps seed accurately and resist duplicate insertion.
- Verify CGHS rate adjustment computes exact Non-NABH (-15%) and General/Private (-5%/+5%) Decimal rates.
- Verify read-only SQLite store handles parallel queries without OperationalError locks.
"""
