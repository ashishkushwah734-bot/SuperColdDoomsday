# Contributing Guide

## Branch Ownership

| Contributor | Branch | Scope |
|---|---|---|
| `ashishkushwah734-bot` | `feat/frontend-ui` | `frontend/` Next.js App Router, camera capture, BBox proof viewer, PDF export |
| `Contributor 2` | `feat/cv-ai-extraction` | `backend/app/cv/`, `backend/app/ai/`, CV/AI test suites |
| `Contributor 3` | `feat/reconciliation-engine` | `backend/app/engine/`, math/temporal/unbundling/synthetic tests |
| `Contributor 4` | `feat/tariff-db-and-api` | `backend/app/core/`, `backend/app/db/`, `backend/app/schemas/`, `backend/app/api/`, `backend/app/workers/`, `deploy/`, `tests/load/` |

## Workflow Rules

1. Branch off `main` into your assigned `feat/*` branch and pull updates with rebase before opening a PR.
2. Keep `backend/app/schemas/` and `frontend/src/types/audit.ts` synchronized whenever API payloads change.
3. Never commit real hospital bills, patient identifiers, `.env` files, or `.db` artifacts.
4. Ensure `pytest`, `ruff check`, `bandit`, `npm run typecheck`, `npm run lint`, `npm test`, and `npm run build` pass before merging to `main`.
