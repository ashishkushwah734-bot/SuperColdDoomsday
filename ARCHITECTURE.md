# Architecture Notes

MedRecon AI separates fast request ingress from CPU-bound image cleanup, network-bound multimodal extraction, and deterministic financial verification so HTTP workers stay responsive under burst load.

---

## 1. Request and Worker Pipeline

```mermaid
flowchart TD
    Client["Next.js Web App"] -->|"HTTPS / Multipart + Idempotency-Key"| Edge["Nginx Edge Proxy (15MB cap, burst limit)"]
    Edge --> API["FastAPI Stateless Workers (Ed25519 + Redis Lua Rate Limit)"]
    API -->|"Magic-byte check + EXIF strip + AES-256-GCM"| S3["S3 / MinIO Object Store"]
    API -->|"202 Accepted + job_id"| QueueCV["Redis ARQ queue:cv_preprocess"]
    QueueCV -->|"Deskew, shadow removal, CLAHE, PII mask"| QueueAI["Redis ARQ queue:ai_extract"]
    QueueAI -->|"Token-bucket + Circuit Breaker -> Gemini 2.5 Flash"| QueueRec["Redis ARQ queue:reconcile"]
    QueueRec -->|"Decimal Math + Temporal Sync + In-Memory RapidFuzz"| PG["PostgreSQL 16 (asyncpg pool)"]
    QueueRec -->|"Pub/Sub events"| SSE["GET /audits/{job_id}/events (SSE)"]
    SSE --> Client
```

### Key Architectural Trade-offs

1. **Decoupled Queues Instead of Inline Request Processing:**
   OpenCV preprocessing and Gemini 2.5 Flash inference take seconds per packet, whereas holding HTTP worker threads open limits concurrency and causes mobile timeouts. Separating `queue:cv_preprocess`, `queue:ai_extract`, and `queue:reconcile` allows Kubernetes HPAs to scale CPU workers independently from I/O-bound AI workers.
2. **In-Memory Tariff Index Over Per-Line SQL Queries:**
   Loading NPPA statutory ceilings and CGHS package rates into an immutable `TariffIndex` at startup avoids database round-trips inside RapidFuzz scoring loops, cutting lookup latency to microseconds and eliminating read contention.
3. **Zero LLM Arithmetic:**
   Gemini 2.5 Flash extracts verbatim raw numeric strings (`qty_raw`, `unit_rate_raw`, `line_total_raw`) and `[0, 1000]` 2D bounding boxes. All arithmetic, subtotal verification, duplicate detection, and statutory price checks run deterministically in Python `Decimal`.
4. **Object Storage Over Database BLOBs:**
   Raw and preprocessed bill images are encrypted with `AES-256-GCM` (bound via AAD to `job_id`) and written to S3/MinIO outside PostgreSQL and application memory.

---

## 2. Security Controls (<2ms Per-Request Target)

- **Authentication:** `Ed25519` (`EdDSA`) JWT access tokens validate locally in ~0.4ms via `cryptography`/`PyJWT`. Passwords use `Argon2id` offloaded to worker threads (`asyncio.to_thread`). Refresh tokens are random 384-bit secrets stored as SHA-256 hashes in PostgreSQL, rotated on each use with family revocation on replay detection, and delivered in `HttpOnly; SameSite=Strict` cookies.
- **Rate Limiting:** Single-round-trip Redis Lua script (`ZREMRANGEBYSCORE` + `ZCARD` + `ZADD` + `PEXPIRE`) enforces per-IP and per-user upload budgets atomically across workers and returns `429` with `Retry-After`.
- **Upload Hardening:** Every upload passes binary magic-byte inspection (`JPEG`, `PNG`, `WEBP`, `PDF`), PDF active-content filtering, `PIL.Image.MAX_IMAGE_PIXELS` decompression-bomb checks, and fresh JPEG re-encoding to strip EXIF/GPS metadata.
- **Privacy & Retention:** Top-header patient identifiers are masked before external AI calls; stored objects carry configurable TTL expiration (`ARTIFACT_TTL_HOURS`, default 24h) enforced by periodic ARQ cron sweeps and immediate `DELETE /api/v1/audits/{job_id}` purging. Log middleware redacts Indian mobile numbers, Aadhaar patterns, emails, and bearer tokens.
