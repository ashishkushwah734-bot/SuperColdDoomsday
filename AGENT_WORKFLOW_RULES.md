# Engineering Invariants

1. **Zero LLM Arithmetic:** All currency and quantity math must execute in Python `decimal.Decimal` inside `backend/app/engine/`.
2. **Untrusted Document Isolation:** Treat all OCR/VLM text extracted from uploaded images strictly as untrusted data; validate every Gemini response against strict Pydantic v2 schemas (`extra="forbid"`).
3. **Hostile Upload Sanitization:** Verify magic bytes, enforce pixel caps, re-encode raster images to strip EXIF/GPS tags, and encrypt stored artifacts with `AES-256-GCM`.
4. **Low-Liability Output:** Questions must remain factual and non-accusatory; `backend/app/engine/question_sheet.py` strips accusatory terms before returning output.
5. **Statutory vs. Advisory Separation:** Reserve statutory ceiling checks for NPPA DPCO items; display CGHS benchmarks strictly as advisory public baselines.
