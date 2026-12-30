"""
FILE: backend/app/ai/gemini_extractor.py
MODULE / OWNER BRANCH: feat/cv-ai-extraction
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Executes parallel 2-page async calls against Gemini 2.5 Flash with Pydantic JSON Schema
enforcement to extract itemized billing rows, clinical timelines, and [0, 1000] BBoxes.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Batch classified pages into 2-page chunks, run bounded concurrent asyncio calls (respecting GEMINI_MAX_CONCURRENT_CHUNKS and GEMINI_REQUEST_TIMEOUT_SECONDS), validate responses via Pydantic v2 response_schema, stream incremental page progress to ephemeral_store.py, and track token usage telemetry.
- Inputs: Classified and PII-masked page image bytes, session_id for incremental progress callbacks, and Gemini client configuration.
- Outputs: ExtractedPacket containing BillLineItem list (raw qty/unit_rate/line_total/gst strings + BBox + confidence), PrintedTotals, ClinicalTimeline events (admission_ts, icu_in_ts, icu_out_ts, ward_transfer_ts, device_removal_ts, discharge_ts + BBox), and token cost telemetry.
- Collaborators (Upstream / Downstream): backend/app/cv/pii_masker.py, backend/app/ai/prompts.py, backend/app/ai/page_classifier.py, backend/app/schemas/extraction.py, backend/app/core/ephemeral_store.py, backend/app/engine/reconciler.py.
- Edge Cases & Failure Behavior: Retry transient HTTP 429/503 with exponential backoff + jitter; split failing 2-page chunk into 1-page retries on partial JSON parse failure; propagate low extraction_confidence accurately so reconciler confidence gate suppresses uncertain findings.

PLANNED TEST COVERAGE (Must pass before any future push):
- Mock Gemini 2.5 Flash SDK client to validate strict Pydantic JSON deserialization for multi-page bill and discharge chunks.
- Verify asyncio concurrency semaphore respects GEMINI_MAX_CONCURRENT_CHUNKS and updates per-page status incrementally.
- Verify transient 429 rate-limit triggers bounded retry and chunk-split fallback before raising ExtractionTimeoutError.
"""
