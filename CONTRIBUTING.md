# Contributing Guide — SuperColdDoomsday (MedRecon AI)

Welcome to the **SuperColdDoomsday** repository for **MedRecon AI** (ACM CODENITE 2027).  
This repository currently runs in **Blueprint-First Mode**: every module contains a strict architectural contract before implementation begins.

---

## 1. Contributor-to-Branch Ownership Map

*(Update placeholder names/GitHub handles below once all four teammates join the repository.)*

| # | Contributor (Editable) | Branch Name | Primary Scope | Owned Paths |
|---|---|---|---|---|
| 1 | `ashishkushwah734-bot` *(Repo Lead, Editable)* | `feat/frontend-ui` | Next.js App Router UI, camera/upload compression, local PII redactor, BBox viewer, Question Sheet export | `frontend/**` |
| 2 | `Contributor 2` *(Editable)* | `feat/cv-ai-extraction` | OpenCV CLAHE pre-processing, top-header PII masker, Gemini 2.5 Flash structured JSON + BBox extractor | `backend/app/cv/**`, `backend/app/ai/**`, `backend/tests/test_cv_*.py`, `backend/tests/test_pii_*.py`, `backend/tests/test_gemini_*.py` |
| 3 | `Contributor 3` *(Editable)* | `feat/reconciliation-engine` | Deterministic Python `Decimal` math, temporal ward/device rules, lab/shorthand unbundling, polite Question Sheet synthesizer | `backend/app/engine/**`, `backend/tests/test_decimal_*.py`, `backend/tests/test_temporal_*.py`, `backend/tests/test_unbundling_*.py`, `backend/tests/test_question_*.py`, `backend/tests/test_reconciler_*.py` |
| 4 | `Contributor 4` *(Editable)* | `feat/tariff-db-and-api` | SQLite NPPA/CGHS DB, RapidFuzz matcher, 15-min RAM TTL store, FastAPI endpoints, Pydantic schemas, CI & scripts | `backend/app/core/**`, `backend/app/schemas/**`, `backend/app/db/**`, `backend/app/api/**`, `backend/app/main.py`, `backend/requirements.txt`, `scripts/**`, `backend/tests/test_ephemeral_*.py`, `backend/tests/test_tariff_*.py`, `backend/tests/test_fuzzy_*.py`, `backend/tests/test_api_*.py` |

---

## 2. Branching & Pull Request Protocol

1. **`main` is protected by convention:** Never commit experimental code directly to `main`.
2. **Work strictly inside your assigned feature branch:**
   ```bash
   git checkout feat/<your-branch>
   git pull origin main --rebase
   ```
3. **Respect module boundaries:** Do not edit files owned by another branch unless coordinating a shared schema change in `backend/app/schemas/` and `frontend/src/types/audit.ts` via PR review.
4. **Replacing blueprints with code (Phase 2+):**
   - Preserve the top-level docstring metadata (`FILE`, `MODULE / OWNER BRANCH`, `PURPOSE`, `ROLE & BEHAVIOR`) when implementing a module, updating `STATUS:` from `Blueprint Only` to `In Progress` or `Implemented`.
   - Implement every test listed in the file's `PLANNED TEST COVERAGE` section before opening a PR to `main`.
5. **Commit message convention:**
   - `docs:` documentation updates
   - `feat(<module>):` new implementation in `frontend`, `cv-ai`, `engine`, or `api-db`
   - `test(<module>):` unit/integration/synthetic benchmark tests
   - `fix(<module>):` bug fixes

---

## 3. Privacy & Test Data Policy

- **NEVER commit real patient hospital bills, discharge summaries, phone numbers, Aadhaar numbers, or UHIDs** to any branch, test fixture, issue, or PR.
- All test fixtures and the 25-bill evaluation suite must use **100% synthetic/fabricated nursing-home bills and discharge notes**.
- Never commit `.env`, `.db`, or `.sqlite` files containing runtime captures.
