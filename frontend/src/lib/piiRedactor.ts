/**
 * FILE: frontend/src/lib/piiRedactor.ts
 * MODULE / OWNER BRANCH: feat/frontend-ui
 * STATUS: Blueprint Only (No executable code yet)
 *
 * PURPOSE:
 * Provides optional client-side canvas blackout masking for top-header patient identifiers
 * (Name, Phone, UHID/Aadhaar) before photos ever leave the caregiver's smartphone.
 *
 * ROLE & BEHAVIOR IN THE PROJECT:
 * - Responsibilities: Apply user-drawn or default top-header redaction rectangles onto an offscreen HTML5 Canvas, rendering irreversible solid blackout boxes while preserving invoice tables below.
 * - Inputs: Compressed image Blob and array of normalized [ymin, xmin, ymax, xmax] redaction boxes drawn or toggled by the user.
 * - Outputs: Masked JPEG Blob with pixel-level redaction applied plus boolean flag indicating client-side masking occurred (supplemented by backend pii_masker.py).
 * - Collaborators (Upstream / Downstream): frontend/src/components/CaptureUploader.tsx, frontend/src/lib/imageCompression.ts, backend/app/cv/pii_masker.py.
 * - Edge Cases & Failure Behavior: Clamp out-of-bounds redaction coordinates to [0, 1000] and ensure zero EXIF GPS/device metadata survives canvas re-encoding.
 *
 * PLANNED TEST COVERAGE (Must pass before any future push):
 * - Verify canvas output zeroes out pixels inside specified redaction bounding box.
 * - Verify coordinates outside [0, 1000] are safely clamped without throwing canvas errors.
 * - Verify zero-box redaction array returns clean re-encoded JPEG stripped of EXIF tags.
 */
