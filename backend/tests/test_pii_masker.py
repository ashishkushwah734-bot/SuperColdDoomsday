"""
FILE: backend/tests/test_pii_masker.py
MODULE / OWNER BRANCH: feat/cv-ai-extraction
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Unit test blueprint verifying DPDP Act 2023 top-header PII blackout masking preserves
itemized billing rows and clinical dates while redacting patient identifiers in RAM.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Assert backend/app/cv/pii_masker.py blacks out synthetic patient header fields (Name, Phone, UHID, Aadhaar) prior to AI extraction.
- Inputs: Synthetic bill and discharge summary PNG/JPEG byte buffers containing synthetic header text and billing lines.
- Outputs: Pytest pixel-region verification and masking metadata assertions.
- Collaborators (Upstream / Downstream): backend/app/cv/pii_masker.py, backend/app/core/config.py.
- Edge Cases & Failure Behavior: Verify fallback conservative header strip activates when explicit header keywords are obscured or skewed.

PLANNED TEST COVERAGE (Must pass before any future push):
- Top-header synthetic identifier strip turns black (pixel intensity == 0) after masking.
- Itemized billing table rows below header remain intact and readable.
- Client-supplied custom redaction boxes combine cleanly with automatic header masking.
"""
