# Backend Package & Environment Plan (`backend/`)

**Owner Branch:** `feat/tariff-db-and-api` (shared runtime across `cv-ai-extraction` & `reconciliation-engine`)  
**Status:** `Blueprint Only` — Dependencies are documented in `backend/requirements.txt` as comments only.

---

## 1. Planned Runtime & Tooling

- **Python Version:** `3.11+` (recommended `3.11` or `3.12` for asyncio TaskGroup, Pydantic v2 performance, and prebuilt OpenCV wheels).
- **Web & Validation:** `fastapi`, `uvicorn[standard]`, `python-multipart`, `pydantic>=2.9`, `pydantic-settings`.
- **Computer Vision & Imaging:** `opencv-python-headless`, `pillow`, `numpy` (CLAHE enhancement, 4-point contour de-skew, adaptive thresholding, blur Laplacian variance, header PII blackout).
- **AI Extraction:** `google-genai` (Gemini 2.5 Flash structured JSON output + normalized `[0, 1000]` 2D bounding boxes).
- **Deterministic Math & Tariffs:** Python stdlib `decimal.Decimal`, `sqlite3`, plus `rapidfuzz` for normalized Indian medical shorthand & NPPA/CGHS matching.
- **Testing & Quality:** `pytest`, `pytest-asyncio`, `httpx` (FastAPI `TestClient`), `ruff`, `mypy`.

---

## 2. Planned Developer Commands (Post-Blueprint Phase)

- **Install:** `pip install -r backend/requirements.txt`
- **Seed Reference Tariffs:** `python -m backend.app.db.seed_tariffs`
- **Run API Dev Server:** `uvicorn backend.app.main:app --reload --port 8000`
- **Run All Tests:** `pytest backend/tests/ -v`
- **Run 25-Bill Synthetic Eval Suite:** `python scripts/run_synthetic_eval.py`
- **Lint & Typecheck:** `ruff check backend/ && mypy backend/`
