"""
FILE: backend/app/cv/pii_masker.py
MODULE / OWNER BRANCH: feat/cv-ai-extraction
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Enforces DPDP Act 2023 data minimization by detecting and masking top-header personal
identifiers (Patient Name, Phone, Address, Aadhaar/UHID) locally before cloud AI inference.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Apply configurable header-band masking plus keyword-anchored region blackout (targeting labels like Name, Patient, Mob, Phone, UHID, IP No, Aadhaar) strictly in RAM while preserving clinical dates, ward names, and itemized billing tables.
- Inputs: Cleaned in-memory image bytes from preprocessor.py, document_type hint (bill vs discharge), and optional client-supplied redaction boxes.
- Outputs: Redacted in-memory image bytes ready for Gemini 2.5 Flash plus MaskingAuditMeta (boxes_masked_count, masking_applied boolean — never storing masked raw text).
- Collaborators (Upstream / Downstream): backend/app/cv/preprocessor.py, backend/app/ai/gemini_extractor.py, backend/app/core/config.py.
- Edge Cases & Failure Behavior: If ENABLE_HEADER_PII_MASKING is true and header band layout is ambiguous, apply conservative top-18% identifier strip mask above table headers rather than risking PII leakage; preserve admission/discharge timestamps needed for temporal sync.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify top-header synthetic Patient Name, Mobile Number, and UHID pixels are zeroed out before VLM payload generation.
- Verify clinical admission/discharge date rows and billing line-item rows remain unmasked and legible.
- Verify client-supplied redaction boxes merge cleanly with server-side header blackout without out-of-bounds errors.
"""
