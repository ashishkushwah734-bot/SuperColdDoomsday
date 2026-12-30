"""
FILE: backend/app/engine/decimal_math.py
MODULE / OWNER BRANCH: feat/reconciliation-engine
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Performs 100% deterministic Python Decimal arithmetic checks across itemized hospital
bill lines, GST calculations, page subtotals, grand totals, and duplicate rows.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Parse sanitized decimal strings (stripping INR commas/currency symbols), verify qty * unit_rate (+ tax/discount) == line_total within 1-paisa/rounding tolerance, cross-check sum of line items vs printed page subtotals and grand total, and cluster exact/near-duplicate charges on identical dates/descriptions.
- Inputs: List of extracted BillLineItem records and PrintedTotals from backend/app/schemas/extraction.py.
- Outputs: List of deterministic AuditFinding candidates (arithmetic_mismatch, total_mismatch, exact_duplicate) with exact Decimal deltas and source BBox citations.
- Collaborators (Upstream / Downstream): backend/app/schemas/extraction.py, backend/app/schemas/audit.py, backend/app/engine/reconciler.py.
- Edge Cases & Failure Behavior: Skip lines with null/unparsed numeric strings or low OCR confidence (< MIN_EXTRACTION_CONFIDENCE) rather than inventing zero values; handle Indian lakh/crore comma formatting (e.g., 1,25,000.00) and legitimate multi-quantity pharmacy splits cleanly.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify qty * unit_rate mismatch (e.g., 2 * 450 != 1,200) yields exact Decimal delta "300.00" with 0% false flags on clean lines.
- Verify Indian comma-formatted amounts (1,12,500.50) and 1-paisa rounding differences do not cause false positives.
- Verify duplicate charge detection separates legitimate twice-daily injections (marked BD/12h or distinct timestamps) from identical same-batch duplicate billing rows.
"""
