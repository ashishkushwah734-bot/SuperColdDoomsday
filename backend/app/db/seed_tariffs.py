"""
FILE: backend/app/db/seed_tariffs.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Initializes and populates the local SQLite reference database from backend/app/db/schema.sql
with official NPPA statutory ceilings, CGHS 2,584+ package baselines, and Indian lab/shorthand maps.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Execute DDL schema safely, load curated NPPA DPCO stent/implant/drug ceilings (e.g., BMS ₹10,762.15 and DES ₹39,186.03 excl. GST), load revised Oct 2025 CGHS procedure datasets, populate medical_shorthand_aliases and lab_panel_hierarchy, and run idempotent upserts.
- Inputs: Structured seed dataset files (JSON/CSV public government schedules) and target TARIFF_SQLITE_PATH.
- Outputs: Populated read-ready SQLite database file (or in-memory sqlite3 connection for unit tests) plus seeded row counts.
- Collaborators (Upstream / Downstream): backend/app/db/schema.sql, backend/app/db/tariff_store.py, scripts/bootstrap_dev.sh, backend/tests/test_reconciler_synthetic_suite.py.
- Edge Cases & Failure Behavior: Use atomic SQLite transactions so partial seed failures roll back cleanly without leaving half-seeded corrupt tariff tables; normalize all search strings consistently.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify seeding into fresh temporary SQLite DB populates NPPA, CGHS, alias, and lab hierarchy tables.
- Verify re-running seed_tariffs.py is idempotent and does not duplicate records.
- Verify NPPA coronary stent BMS (1076215 paise) and DES (3918603 paise) values match exact DPCO Schedule-I ceilings.
"""
