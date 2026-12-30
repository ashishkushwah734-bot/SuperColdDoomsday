"""
FILE: backend/app/db/tariff_store.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Provides read-only SQLite query access to NPPA statutory ceiling rows, CGHS advisory
package rates adjusted for City Tier/NABH/Ward, shorthand expansions, and lab hierarchies.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Query candidate NPPA and CGHS records efficiently, compute deterministic CGHS adjusted reference rates (City Tier X/Y/Z, Non-NABH -15%, General Ward -5%, Private Ward +5%) using Python Decimal, and return lab panel subsumption maps and abbreviation definitions.
- Inputs: Target SQLite DB path, FacilityContext (city_tier, is_nabh, ward_category), and candidate search terms.
- Outputs: Typed TariffCandidate records, LabHierarchyMap, and ShorthandDefinition objects.
- Collaborators (Upstream / Downstream): backend/app/db/schema.sql, backend/app/db/seed_tariffs.py, backend/app/db/fuzzy_matcher.py, backend/app/engine/unbundling_rules.py.
- Edge Cases & Failure Behavior: Open SQLite in URI ?mode=ro to prevent locks across concurrent async requests; raise clear DatabaseNotSeededError if database tables are missing.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify CGHS adjusted rate applies -15% Non-NABH and -5%/+5% ward multipliers using Decimal precision.
- Verify shorthand lookup returns caregiver-friendly explanations for CSSD, RMO, and OT.
- Verify concurrent read queries across multiple asyncio tasks complete without SQLite locking errors.
"""
