# FILE: scripts/bootstrap_dev.sh
# MODULE / OWNER BRANCH: feat/tariff-db-and-api
# STATUS: Blueprint Only (No executable code yet)
#
# PURPOSE:
# Outlines the planned one-command local developer bootstrap workflow for creating
# the Python virtual environment, seeding the SQLite NPPA/CGHS tariff DB, and
# preparing the Next.js frontend environment.
#
# ROLE & BEHAVIOR IN THE PROJECT:
# - Responsibilities: Standardize repeatable developer onboarding across contributors' machines.
# - Inputs: Local Python 3.11+, Node.js 20+, .env.example, backend/requirements.txt, frontend/PACKAGE_PLAN.md.
# - Outputs: Configured .venv, seeded local SQLite tariff DB, and ready frontend dependencies.
# - Collaborators (Upstream / Downstream): backend/requirements.txt, backend/app/db/seed_tariffs.py, frontend/PACKAGE_PLAN.md
# - Edge Cases & Failure Behavior: Must abort cleanly if Python < 3.11 or Node < 20, and must never overwrite an existing user .env file.
#
# PLANNED TEST COVERAGE (Must pass before any future push):
# - Dry-run shell syntax check (bash -n) once implemented.
# - Verify idempotent re-execution when .venv and tariffs.db already exist.
# - Verify .env is copied from .env.example only if .env is absent.
#
# PLANNED BOOTSTRAP STEPS (Implement after blueprint freeze):
# 1. Verify Python >= 3.11 and Node.js >= 20 are on PATH.
# 2. Create Python venv (.venv) and install backend/requirements.txt.
# 3. Copy .env.example to .env if missing.
# 4. Run python -m backend.app.db.seed_tariffs to populate SQLite NPPA/CGHS tables.
# 5. Inside frontend/, run npm install and verify next dev readiness.
