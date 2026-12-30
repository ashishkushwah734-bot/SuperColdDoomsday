# System Architecture — MedRecon AI (SuperColdDoomsday)

This document defines the blueprint architecture for **MedRecon AI**, a smartphone-first out-of-pocket hospital bill and discharge-summary contradiction auditor designed for Indian Tier-2 and Tier-3 private nursing homes.

---

## 1. End-to-End 5-Stage Hybrid Pipeline

```mermaid
flowchart TD
    U["Caregiver Mobile Browser (Next.js App)"] -->|"1. DPDP Consent + Client JPEG Compression"| API["FastAPI REST Gateway (backend/app/api)"]
    API -->|"2. Ephemeral Session in RAM (15-min TTL)"| RAM["Ephemeral RAM Store (backend/app/core/ephemeral_store.py)"]
    API -->|"3. De-skew, CLAHE, Blur Score, Header PII Mask"| CV["OpenCV Pre-Processor & PII Masker (backend/app/cv)"]
    CV -->|"4. Parallel 2-Page Async Chunks"| AI["Gemini 2.5 Flash Extractor (backend/app/ai)"]
    AI -->|"Strict Pydantic JSON + 0-1000 BBoxes"| MATH["Deterministic Decimal Math Engine (backend/app/engine/decimal_math.py)"]
    AI -->|"Clinical Timeline JSON"| TIME["Cross-Doc Temporal Sync (backend/app/engine/temporal_sync.py)"]
    AI -->|"Normalized Billing Items"| UNB["Lab & Shorthand Unbundling Rules (backend/app/engine/unbundling_rules.py)"]
    AI -->|"Item Descriptions & Salt Names"| DB["SQLite NPPA/CGHS + RapidFuzz Matcher (backend/app/db)"]
    MATH --> REC["Audit Reconciler & Confidence Gate (backend/app/engine/reconciler.py)"]
    TIME --> REC
    UNB --> REC
    DB --> REC
    REC -->|"Low-Liability Filter + Top 3-5 Findings"| QS["Calm Question Sheet Synthesizer (backend/app/engine/question_sheet.py)"]
    QS -->|"JSON Report + Cropped BBox Proof"| U
```

---

## 2. Module Boundaries & Data Contracts

### Stage 1 — Mobile Capture & DPDP Consent (`feat/frontend-ui`)
- **Zero-Install Mobile Web:** Caregiver opens the Next.js App Router web app, accepts a concise DPDP Act 2023 notice, and captures or selects itemized bill and discharge summary pages.
- **Weak-Network Optimization:** `frontend/src/lib/imageCompression.ts` compresses captures client-side to bounded JPEG payloads before upload.
- **Optional Local Preview Masking:** `frontend/src/lib/piiRedactor.ts` supports client-side header redaction overlays prior to transmission, backed up by mandatory server-side masking.

### Stage 2 — OpenCV Cleanup & Local PII Masking (`feat/cv-ai-extraction`)
- **Perspective & Contrast Rescue:** `backend/app/cv/preprocessor.py` runs four-point contour de-warping, CLAHE (Contrast Limited Adaptive Histogram Equalization) for faded thermal receipts, adaptive thresholding, rubber-stamp ink attenuation, and Laplacian/glare quality scoring.
- **Mandatory Header Redaction:** `backend/app/cv/pii_masker.py` masks top-header Patient Name, Phone Number, Address, and UHID/Aadhaar regions in memory **before** any image leaves the server for Gemini 2.5 Flash.

### Stage 3 — Multimodal Structured Extraction (`feat/cv-ai-extraction`)
- **Page Routing:** `backend/app/ai/page_classifier.py` classifies each page (`itemized_bill`, `discharge_summary`, `pharmacy_receipt`, or `unreadable`).
- **Parallel 2-Page Chunking:** `backend/app/ai/gemini_extractor.py` dispatches 2-page chunks concurrently via `asyncio` to Gemini 2.5 Flash with `response_mime_type="application/json"` enforced against Pydantic schemas in `backend/app/schemas/extraction.py`.
- **2D Visual Proof:** Every extracted bill row and clinical timeline event carries normalized `[ymin, xmin, ymax, xmax]` coordinates on `[0, 1000]` plus an OCR/extraction confidence score.
- **Unit Cost Model:** ~18,000 input + ~4,000 output tokens for a typical 10-page packet projects to `~$0.015` (`~₹1.30`) raw API cost at `$0.30/1M` input and `$2.50/1M` output.

### Stage 4 — Deterministic Math, Temporal Sync & Tariff Lookup (`feat/reconciliation-engine` & `feat/tariff-db-and-api`)
- **Zero-LLM Arithmetic (`decimal_math.py`):** Uses Python `decimal.Decimal` (`ROUND_HALF_UP`) exclusively to verify `qty * unit_rate == line_total`, GST percentages, page subtotals, grand total discrepancies, and exact/near-duplicate line clustering.
- **Temporal Alignment (`temporal_sync.py`):** Aligns clinical milestones (`admission_ts`, `icu_in_ts`, `icu_out_ts`, `ward_transfer_ts`, `device_removal_ts`, `discharge_ts`) against dated ledger items to surface post-transfer ICU carryover, post-removal equipment rent, and out-of-window charges.
- **Unbundling & Shorthand (`unbundling_rules.py`):** Maps Indian hospital abbreviations (`CSSD`, `RMO`, `OT`) and lab panel hierarchies (`CBC` -> `Hb/TLC/DLC/Platelets`, `LFT` -> `SGOT/SGPT/Bilirubin`, `RFT` -> `Urea/Creatinine`) on the same service date.
- **Statutory vs. Advisory Tariffs (`tariff_store.py`, `fuzzy_matcher.py`):**
  - **NPPA Statutory Ceilings:** Coronary stents (`BMS ₹10,762.15`, `DES ₹39,186.03` excl. GST), orthopaedic knee implants (DPCO Para 19), and scheduled DPCO formulations. Flagged carefully with GST + batch/MRP verification questions.
  - **CGHS Advisory Reference:** 2,584+ procedures (Oct 13, 2025 OM) adjusted by City Tier (`X`/`Y`/`Z`), Hospital Accreditation (`NABH` vs `Non-NABH -15%`), and Ward (`General -5%`, `Semi-Private 0%`, `Private +5%`). Never labeled as illegal overcharging.

### Stage 5 — Confidence Gate & Low-Liability Question Sheet (`feat/reconciliation-engine` & `feat/frontend-ui`)
- **Confidence Gate:** Findings originating from low-clarity crops (`blur_score` or `extraction_confidence` below threshold) are suppressed to hold clean-bill false positives `< 5%`.
- **Vocabulary Sanitizer:** `question_sheet.py` forbids `"fraud"`, `"scam"`, `"illegal"`, `"overcharged"`, or clinical commentary, outputting top 3–5 calm, polite billing-desk questions with linked `[0, 1000]` BBox crops.

---

## 3. DPDP Act 2023 & Ephemeral Lifecycle

1. **Consent First:** Explicit plain-language consent before upload (`ConsentBanner.tsx`).
2. **RAM-Only Storage:** `ephemeral_store.py` holds session bytes and JSON state strictly in memory (`dict` + TTL sweeper). No raw images or patient PDFs are written to SQLite or local disk.
3. **15-Minute Auto-Purge + Manual Purge:** Every session expires automatically after 900 seconds (`EPHEMERAL_TTL_SECONDS=900`), and `DELETE /api/v1/audits/{session_id}` allows immediate caregiver-triggered deletion after downloading the Question Sheet.

---

## 4. Target SLA & Synthetic Evaluation Gates

| Metric | Target Gate (Pre-Deployment Benchmark) | Verification Owner |
|---|---|---|
| End-to-end latency (10-page packet) | `< 90 seconds` (progress visible `< 10s`) | `feat/cv-ai-extraction` + `feat/tariff-db-and-api` |
| Line-item schema capture (degraded scans) | `>= 95%` | `feat/cv-ai-extraction` |
| Deterministic math false flags | `0%` (`100%` accuracy) | `feat/reconciliation-engine` |
| Ward-transfer & duplicate recall | `100%` on injected synthetic suite | `feat/reconciliation-engine` |
| Clean-bill specificity (10 clean controls) | `>= 95%` (`< 5%` false-positive rate) | `feat/reconciliation-engine` |
