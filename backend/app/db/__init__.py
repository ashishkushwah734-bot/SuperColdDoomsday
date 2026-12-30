"""
FILE: backend/app/db/__init__.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Marks backend/app/db as a Python package housing the SQLite NPPA/CGHS reference schema,
seed loader, read-only tariff lookup store, and RapidFuzz matcher.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Expose TariffStore, RapidFuzzTariffMatcher, and seed_tariff_database helpers.
- Inputs: SQLite file path from config.py and normalized bill item descriptions.
- Outputs: Statutory NPPA ceiling records, advisory CGHS benchmark packages, and clinical shorthand aliases.
- Collaborators (Upstream / Downstream): backend/app/db/schema.sql, backend/app/db/seed_tariffs.py, backend/app/db/tariff_store.py, backend/app/db/fuzzy_matcher.py.
- Edge Cases & Failure Behavior: Ensure reference tariff DB opens in read-only mode during request serving so concurrent audits never encounter SQLite write-lock contention.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify package exports load cleanly without creating an empty database file on import.
- Verify read-only SQLite URI connections work concurrently under async FastAPI tests.
- Verify missing DB file surfaces an explicit DatabaseNotSeededError guiding bootstrap execution.
"""
