"""
FILE: backend/app/cv/__init__.py
MODULE / OWNER BRANCH: feat/cv-ai-extraction
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Marks backend/app/cv as a Python package exposing OpenCV thermal-bill pre-processing
and DPDP Act 2023 top-header PII redaction interfaces.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Expose public CV pipeline entrypoints (preprocess_page, mask_header_pii) cleanly once implemented.
- Inputs: Raw in-memory page image bytes from ephemeral_store.py and audit route handlers.
- Outputs: Re-exported pre-processing functions and quality-score dataclasses/schemas.
- Collaborators (Upstream / Downstream): backend/app/cv/preprocessor.py, backend/app/cv/pii_masker.py, backend/app/api/routes/audits.py.
- Edge Cases & Failure Behavior: Keep package import lightweight; defer heavy OpenCV initialization errors until runtime pre-processing calls if native libs are absent.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify package imports cleanly without side-effect disk I/O.
- Verify public __all__ exports match preprocessor.py and pii_masker.py symbols.
- Verify module loads under Python 3.11+ without circular imports.
"""
