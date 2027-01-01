# Backend Environment & Commands (`backend/`)

- Runtime: Python 3.11+, FastAPI, Uvicorn/Gunicorn, SQLAlchemy Async (`asyncpg` / `aiosqlite`), Alembic, Redis + ARQ, aioboto3 (S3/MinIO), PyJWT (`EdDSA`), cryptography (`AES-256-GCM`), argon2-cffi, OpenCV headless, Pillow, Google GenAI SDK, RapidFuzz, Prometheus client.
- Commands:
  - `pytest backend/tests -v`
  - `python scripts/run_synthetic_eval.py --offline-fixtures`
  - `ruff check backend/app backend/tests scripts`
  - `bandit -r backend/app -c backend/pyproject.toml`
  - `pip-audit -r backend/requirements.txt`
