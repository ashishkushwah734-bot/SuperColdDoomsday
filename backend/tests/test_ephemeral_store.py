"""
FILE: backend/tests/test_ephemeral_store.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Unit test blueprint verifying DPDP Act 2023 RAM-only session persistence, 15-minute TTL
expiration, background sweeper cleanup, and immediate caregiver deletion.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Exercise backend/app/core/ephemeral_store.py under simulated clock advancement and concurrent asyncio updates.
- Inputs: Synthetic session records, mocked monotonic timestamps, and short test TTL settings.
- Outputs: Pytest async assertions verifying strict memory-only lifecycle and zero leakage after expiration.
- Collaborators (Upstream / Downstream): backend/app/core/ephemeral_store.py, backend/app/core/config.py.
- Edge Cases & Failure Behavior: Verify concurrent reads/deletes during sweeper cycles do not raise RuntimeError (dictionary changed size during iteration).

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify session becomes inaccessible immediately upon reaching expires_at timestamp.
- Verify periodic sweeper clears expired sessions safely under concurrent asyncio access.
- Verify delete_session wipes references immediately and reports accurate active_session_count.
"""
