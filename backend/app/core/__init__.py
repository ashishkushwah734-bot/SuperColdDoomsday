"""
FILE: backend/app/core/__init__.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Marks backend/app/core as a Python package exposing validated environment settings
and the DPDP Act 2023 ephemeral RAM-only session store.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Re-export typed application settings (get_settings) and the singleton EphemeralAuditStore instance.
- Inputs: Environment variables parsed via pydantic-settings and session lifecycle calls.
- Outputs: Configured Settings and EphemeralAuditStore symbols.
- Collaborators (Upstream / Downstream): backend/app/core/config.py, backend/app/core/ephemeral_store.py, backend/app/main.py.
- Edge Cases & Failure Behavior: Ensure thread/async-safe singleton initialization under uvicorn worker reloads.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify core package exports Settings and EphemeralAuditStore cleanly.
- Verify test overrides can inject isolated EphemeralAuditStore instances.
- Verify module import does not fail when optional env vars are unset.
"""
