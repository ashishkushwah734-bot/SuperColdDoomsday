from decimal import Decimal

from backend.app.engine.decimal_math import parse_indian_decimal, run_decimal_math_checks
from backend.app.schemas.extraction import BillLineItem, BoundingBox2D, PrintedTotals

_BOX = BoundingBox2D(ymin=100, xmin=50, ymax=140, xmax=900)


def test_indian_decimal_parsing_and_precision():
    assert parse_indian_decimal("Rs. 1,24,500.50") == Decimal("124500.50")
    assert parse_indian_decimal("(250.00)") == Decimal("-250.00")
    assert parse_indian_decimal("unreadable") is None


def test_detects_line_math_total_mismatch_and_duplicates_with_zero_clean_false_flags():
    clean_lines = [
        BillLineItem(
            page_index=0,
            line_index=1,
            raw_description="Ceftriaxone 1g Inj BD Morning",
            service_date="2026-11-10",
            qty_raw="1",
            unit_rate_raw="59.20",
            line_total_raw="59.20",
            bbox=_BOX,
            confidence=0.95,
        ),
        BillLineItem(
            page_index=0,
            line_index=2,
            raw_description="Ceftriaxone 1g Inj BD Evening",
            service_date="2026-11-10",
            qty_raw="1",
            unit_rate_raw="59.20",
            line_total_raw="59.20",
            bbox=_BOX,
            confidence=0.95,
        ),
    ]
    totals = [PrintedTotals(page_index=0, grand_total_raw="118.40", bbox=_BOX, confidence=0.95)]
    findings, bill_total = run_decimal_math_checks(clean_lines, totals)
    assert findings == []
    assert bill_total == Decimal("118.40")

    bad_lines = [
        BillLineItem(
            page_index=0,
            line_index=1,
            raw_description="CSSD Pack",
            service_date="2026-11-11",
            qty_raw="2",
            unit_rate_raw="450.00",
            line_total_raw="1200.00",
            bbox=_BOX,
            confidence=0.95,
        ),
        BillLineItem(
            page_index=0,
            line_index=2,
            raw_description="RMO Visit",
            service_date="2026-11-11",
            qty_raw="1",
            unit_rate_raw="500.00",
            line_total_raw="500.00",
            bbox=_BOX,
            confidence=0.95,
        ),
        BillLineItem(
            page_index=0,
            line_index=3,
            raw_description="RMO Visit",
            service_date="2026-11-11",
            qty_raw="1",
            unit_rate_raw="500.00",
            line_total_raw="500.00",
            bbox=_BOX,
            confidence=0.95,
        ),
    ]
    bad_totals = [
        PrintedTotals(page_index=0, grand_total_raw="2500.00", bbox=_BOX, confidence=0.95)
    ]
    bad_findings, _ = run_decimal_math_checks(bad_lines, bad_totals)
    categories = {f.category for f in bad_findings}
    assert categories == {"arithmetic_mismatch", "total_mismatch", "exact_duplicate"}
