# Agent & Developer Workflow Rules — MedRecon AI

Every human contributor and AI coding agent working on **SuperColdDoomsday / MedRecon AI** must obey these architectural and operational rules.

---

## 1. Blueprint Phase vs. Implementation Phase

- **Blueprint Phase (Current):** Source and test files contain structured docstrings/comments ONLY (`""" ... """` in `.py`, `/** ... */` in `.ts/.tsx/.css`, `#`/`--` comments in configs/SQL/scripts). Zero executable statements are permitted until the team transitions a branch to implementation.
- **Implementation Phase:** Before writing code in any file, read its blueprint docstring completely—especially `Inputs`, `Outputs`, `Collaborators`, `Edge Cases`, and `PLANNED TEST COVERAGE`.

---

## 2. Non-Negotiable Engineering Invariants

1. **Zero LLM Arithmetic:**
   - Never ask Gemini 2.5 Flash to compute totals, verify whether `qty * rate == amount`, or judge whether an item is an overcharge.
   - All numeric operations must use Python `decimal.Decimal` inside `backend/app/engine/decimal_math.py`.

2. **DPDP Act 2023 Ephemeral Data Handling:**
   - Never persist raw uploaded patient images or unmasked OCR text to disk (`open(..., "wb")`, S3, or SQLite BLOBs).
   - `backend/app/cv/pii_masker.py` must mask Patient Name, Phone, and UHID/Aadhaar before `backend/app/ai/gemini_extractor.py` invokes external APIs.
   - `backend/app/core/ephemeral_store.py` must enforce the 15-minute TTL (`EPHEMERAL_TTL_SECONDS=900`) and immediate manual deletion.

3. **Low-Liability Output Guardrails:**
   - `backend/app/ai/prompts.py` and `backend/app/engine/question_sheet.py` must forbid accusatory or diagnostic terms (`"fraud"`, `"scam"`, `"illegal"`, `"overcharged"`, `"malpractice"`, `"unnecessary treatment"`).
   - Every finding must be framed as a polite, factual clarification question grounded in cited page/line/BBox evidence.

4. **NPPA Statutory vs. CGHS Advisory Separation:**
   - Only DPCO-scheduled drugs/devices (coronary stents, knee implants, scheduled formulations) may generate statutory ceiling verification prompts—and must mention GST and batch/MRP verification.
   - CGHS rates (2,584+ procedures) must always be labeled as **public reference context**, never as binding hospital price caps.

5. **Confidence Gating Against False Positives:**
   - Low-confidence OCR crops (`blur_score` or `extraction_confidence` below threshold) must be suppressed rather than guessed, keeping clean-bill false positives `< 5%`.

---

## 3. Contract Synchronization & Pre-Push Verification

- Any field rename or schema change in `backend/app/schemas/extraction.py` or `backend/app/schemas/audit.py` **must** be mirrored in `frontend/src/types/audit.ts` in the same PR.
- No branch may merge into `main` unless:
  1. All planned tests for modified modules pass (`pytest` for backend, Jest/Vitest + TypeScript check for frontend).
  2. No secrets (`.env`, `GEMINI_API_KEY`) or real patient fixtures exist in `git diff`.
  3. Cross-document rules maintain `0%` deterministic math false flags and `< 5%` clean-bill false-positive rate on the synthetic suite (`scripts/run_synthetic_eval.py`).
