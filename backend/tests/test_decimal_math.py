"""
FILE: backend/tests/test_decimal_math.py
MODULE / OWNER BRANCH: feat/reconciliation-engine
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Unit test blueprint verifying zero-LLM Decimal arithmetic checks, Indian comma number
parsing, GST verification, subtotal checks, and duplicate line-item clustering.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Exhaustively test backend/app/engine/decimal_math.py against precision edge cases, rounding boundaries, and clean vs corrupted line items.
- Inputs: Synthetic BillLineItem and PrintedTotals fixtures using Decimal string values.
- Outputs: Pytest assertions guaranteeing 0% math false flags on clean inputs and 100% recall on arithmetic errors.
- Collaborators (Upstream / Downstream): backend/app/engine/decimal_math.py, backend/app/schemas/extraction.py.
- Edge Cases & Failure Behavior: Verify malformed non-numeric OCR strings or null rates skip arithmetic flagging safely without throwing InvalidOperation.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify exact Decimal detection of qty * rate != total and printed subtotal != sum(lines).
- Verify Indian formatting ("₹ 1,24,500.50") and 1-paisa rounding tolerances produce 0 false flags.
- Verify unparsed/null quantity strings skip cleanly instead of crashing Decimal conversion.
"""
