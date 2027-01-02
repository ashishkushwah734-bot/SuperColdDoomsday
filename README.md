<p align="center">
  <img src="./assets/logo/logo-dark-bg.png" alt="SuperColdDoomsday MedRecon AI" width="480" />
</p>

# MedRecon AI

Hospital bill and discharge-summary reconciliation platform built for cash-paying families in India. Caregivers upload photos or PDFs of multi-page nursing-home bills alongside a discharge summary, and receive a concise clarification question sheet with cropped visual proof in under 90 seconds.

---

## Architecture Summary

- **Edge Proxy (`deploy/nginx/nginx.conf`):** HTTP/2 termination, gzip compression, keepalive upstream pooling, 15 MB per-file upload limit, and edge burst rate limiting.
- **Stateless API (`backend/app/main.py`):** FastAPI on Uvicorn/Gunicorn workers with `asyncpg`, `redis.asyncio`, Ed25519 (`EdDSA`) JWT access tokens, Argon2id password hashing, rotating HTTP-only refresh tokens, and a single-round-trip Redis Lua sliding-window rate limiter.
- **Separated Worker Queues (`backend/app/workers/`):**
  - `queue:cv_preprocess`: OpenCV 4-point contour deskewing, Hough line angle correction, shadow normalization, LAB CLAHE enhancement, Laplacian sharpness scoring, and top-header PII masking.
  - `queue:ai_extract`: Parallel 2-page async Gemini 2.5 Flash extraction with strict Pydantic schema validation, token-bucket smoothing, exponential backoff, and a circuit breaker.
  - `queue:reconcile`: Pure Python `Decimal` math verification, cross-document ward/device timeline reconciliation, same-date lab panel unbundling checks, and RapidFuzz matching against an in-memory NPPA/CGHS tariff index.
  - `queue:dlq`: Dead-letter queue for failed jobs, plus `Idempotency-Key` protection on uploads and SSE progress streaming (`/api/v1/audits/{job_id}/events`).
- **Storage & Privacy:** Uploaded scans are verified by magic bytes, checked against decompression-bomb pixel caps, re-encoded to strip EXIF/GPS metadata, encrypted with `AES-256-GCM`, and stored in S3/MinIO with configurable TTL auto-purge and one-tap user deletion.
- **Frontend (`frontend/`):** Mobile-first Next.js App Router, React, TypeScript, and Tailwind CSS interface with client-side JPEG compression, live SSE progress tracking, an interactive bounding-box proof viewer, and client-side PDF export.

---

## Live Deployment

- **Web App (Vercel):** `https://medrecon-ai.vercel.app`
- **API Health (Render Free Docker):** `https://medrecon-api.onrender.com/health/ready`
- **Free-Tier Topology (`DEPLOY_PROFILE=free_single_node`):** Runs FastAPI and an in-process async job worker in one 512 MB container (`Dockerfile.free`), warms the backend on landing with a non-blocking `/health/live` ping, retries transient cold-start `502`/`503`/`504` responses, runs an hourly 24-hour scan purge task, and disables unauthenticated `/metrics` access in production unless `METRICS_AUTH_TOKEN` is set.
- **Database & Storage (Supabase):** PostgreSQL 17 over IPv4 transaction pooling with RLS enabled on all `public` tables (`0002_enable_rls`), encrypted page images in private Supabase Storage served via short-lived signed URLs, and read-only in-memory NPPA (`277` DPCO formulations/implants) and CGHS (`1,543` Delhi/NCR procedures) catalogs.

---

## Quick Start (Docker Stack)

1. Copy the environment file and set strong secrets (`AES_MASTER_KEY_B64`, Ed25519 PEM keys, `GEMINI_API_KEY`, Postgres/S3 credentials):
   ```bash
   cp .env.example .env
   ```
2. Start the full stack (`nginx`, `frontend`, `backend-api`, `worker-cv`, `worker-ai`, `worker-reconcile`, `postgres`, `redis`, `minio`, `prometheus`, `grafana`):
   ```bash
   docker compose up --build -d
   ```
3. Run Alembic migrations against PostgreSQL:
   ```bash
   docker compose exec backend-api alembic -c backend/alembic.ini upgrade head
   ```
4. Open `http://localhost` (or `http://localhost:3000` for direct frontend dev).

---

## Local Development & Verification

### Backend (Python 3.11+)
```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt

# Run tests and 25-bill synthetic benchmark
pytest backend/tests -v
python scripts/run_synthetic_eval.py --offline-fixtures

# Run local API server (development/test mode without external Redis/Postgres)
APP_ENV=development QUEUE_BACKEND=memory STORAGE_BACKEND=local_memory EXTRACTION_PROVIDER=replay uvicorn backend.app.main:app --reload --port 8000
```

### Frontend (Node 20+)
```bash
cd frontend
npm ci
npm run typecheck
npm run lint
npm test
npm run build
```

### Security & Load Testing
```bash
bandit -r backend/app -c backend/pyproject.toml
pip-audit -r backend/requirements.txt
cd frontend && npm audit
locust -f tests/load/locustfile.py --headless -u 50 -r 10 -t 15s --host http://127.0.0.1:8000
```

---

## Repository Layout

```text
SuperColdDoomsday/
├── backend/
│   ├── alembic/             # Database schema migrations
│   ├── app/
│   │   ├── api/routes/      # Auth, health, and audit REST + SSE endpoints
│   │   ├── core/            # Config, Ed25519/Argon2 security, AES-GCM crypto, Redis Lua limiter, S3 storage, metrics
│   │   ├── cv/              # OpenCV CLAHE/deskew preprocessing and header PII masking
│   │   ├── ai/              # Gemini 2.5 Flash structured extractor, rate limiter, circuit breaker
│   │   ├── db/              # SQLAlchemy async models, NPPA/CGHS seeder, in-memory RapidFuzz tariff index
│   │   ├── engine/          # Decimal math, temporal sync, lab unbundling, polite question sheet generator
│   │   ├── schemas/         # Strict Pydantic v2 API and extraction contracts
│   │   └── workers/         # Separated ARQ Redis worker queues and TTL purge cron
│   └── tests/               # Unit, security, integration, and 25-bill synthetic tests
├── deploy/
│   ├── nginx/               # Edge reverse proxy config
│   ├── prometheus/          # Scrape config
│   ├── grafana/             # Dashboard provisioning
│   └── k8s/                 # Deployments, Services, Ingress, NetworkPolicy, and HPAs
├── frontend/                # Next.js App Router web application and Vitest suite
├── scripts/                 # Bootstrap and synthetic evaluation runner
├── tests/load/              # Locust and k6 concurrency load tests
├── docker-compose.yml
├── ARCHITECTURE.md
└── CONTRIBUTING.md
```
