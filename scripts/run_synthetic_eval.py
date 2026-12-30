"""
FILE: scripts/run_synthetic_eval.py
MODULE / OWNER BRANCH: feat/tariff-db-and-api
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
CLI evaluation runner executing the 25-bill physical/synthetic benchmark suite
(15 controlled anomaly packets + 10 clean controls) to verify pre-deployment gates.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Load 25 synthetic nursing-home document pairs (supporting both offline JSON fixtures for deterministic engine CI and optional live CV+Gemini image mode for end-to-end SLA timing), compute line capture rate, math false-flag rate, ward/duplicate recall, clean-bill specificity, and p95 latency (<90s), and exit non-zero if any gate fails.
- Inputs: CLI flags (--offline-fixtures | --live-images, --dataset-dir), seeded SQLite tariff DB, and optional GEMINI_API_KEY in live mode.
- Outputs: Console markdown/JSON scorecard reporting exact acceptance metrics (target: >=95% capture, 0% math false flags, 100% ward/dup recall, <5% clean-bill false positives, <90s SLA).
- Collaborators (Upstream / Downstream): backend/app/engine/reconciler.py, backend/app/cv/preprocessor.py, backend/app/ai/gemini_extractor.py, backend/app/db/seed_tariffs.py, backend/tests/test_reconciler_synthetic_suite.py.
- Edge Cases & Failure Behavior: Refuse live-image evaluation cleanly if GEMINI_API_KEY is missing while keeping --offline-fixtures fully runnable without external keys or network access.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify --offline-fixtures mode runs deterministically in CI and enforces 0% math false flags and <5% clean-bill false positives.
- Verify CLI exits with non-zero code when simulated synthetic dataset breaches any target threshold.
- Verify summary report never writes patient-like synthetic images or API keys into repository root.
"""
