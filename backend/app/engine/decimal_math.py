import re
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from backend.app.db.seed_tariffs import normalize_medical_text
from backend.app.schemas.audit import AuditFinding, EvidenceRef
from backend.app.schemas.extraction import BillLineItem, PrintedTotals

_CURRENCY_STRIP_RE = re.compile(r"(?i)(?:rs\.?|inr|₹|\s|,)")
_NUMBER_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
_DOSE_SPLIT_CUE_RE = re.compile(
    r"\b(?:bd|tds|qid|od|hs|morning|evening|night|dose\s*\d|repeat|2nd|3rd|12h|8h)\b"
)
_TWO_DP = Decimal("0.01")
_ROUNDING_TOLERANCE = Decimal("0.05")


def parse_indian_decimal(raw: str | None) -> Decimal | None:
    if raw is None:
        return None
    cleaned = _CURRENCY_STRIP_RE.sub("", raw.strip())
    if not cleaned:
        return None
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1]
    if not _NUMBER_RE.match(cleaned):
        return None
    try:
        return Decimal(cleaned).quantize(_TWO_DP, rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return None


def _compute_total_bill_inr(
    line_items: list[BillLineItem],
    printed_totals: list[PrintedTotals],
) -> Decimal:
    for tot in printed_totals:
        parsed_grand = parse_indian_decimal(tot.grand_total_raw)
        if parsed_grand is not None and parsed_grand > Decimal("0.00"):
            return parsed_grand
    running = Decimal("0.00")
    for item in line_items:
        amt = parse_indian_decimal(item.line_total_raw)
        if amt is not None:
            running += amt
    return running.quantize(_TWO_DP, rounding=ROUND_HALF_UP)


def run_decimal_math_checks(
    line_items: list[BillLineItem],
    printed_totals: list[PrintedTotals],
    min_confidence: float = 0.72,
) -> tuple[list[AuditFinding], Decimal]:
    findings: list[AuditFinding] = []
    parsed_line_sum = Decimal("0.00")
    all_lines_parsed = True

    for item in line_items:
        line_total = parse_indian_decimal(item.line_total_raw)
        if line_total is not None:
            parsed_line_sum += line_total
        else:
            all_lines_parsed = False

        if item.confidence < min_confidence:
            continue

        qty = parse_indian_decimal(item.qty_raw)
        rate = parse_indian_decimal(item.unit_rate_raw)
        tax = parse_indian_decimal(item.tax_raw) or Decimal("0.00")
        discount = parse_indian_decimal(item.discount_raw) or Decimal("0.00")
        if qty is None or rate is None or line_total is None:
            continue

        expected = ((qty * rate) + tax - discount).quantize(_TWO_DP, rounding=ROUND_HALF_UP)
        delta = (line_total - expected).copy_abs()
        if delta > _ROUNDING_TOLERANCE:
            findings.append(
                AuditFinding(
                    id=f"math-p{item.page_index}-l{item.line_index}",
                    category="arithmetic_mismatch",
                    title=f"Line Total Mismatch (Page {item.page_index + 1}, Line {item.line_index})",
                    polite_question=(
                        f"Page {item.page_index + 1}, Line {item.line_index} ('{item.raw_description}') "
                        f"shows {item.qty_raw} x Rs.{rate} = Rs.{expected}, while the printed total is "
                        f"Rs.{line_total}. Could you help verify the Rs.{delta} difference?"
                    ),
                    explanation=f"Expected Rs.{expected} based on printed quantity and unit rate; printed total is Rs.{line_total}.",
                    impact_inr=str(delta),
                    confidence=item.confidence,
                    evidence=[
                        EvidenceRef(
                            doc_role="itemized_bill",
                            page_index=item.page_index,
                            line_index=item.line_index,
                            bbox=item.bbox,
                            excerpt=f"{item.raw_description} | Qty {item.qty_raw} x {item.unit_rate_raw} = {item.line_total_raw}",
                        )
                    ],
                )
            )

    if all_lines_parsed and line_items:
        grand_printed: Decimal | None = None
        grand_ref: PrintedTotals | None = None
        for tot in printed_totals:
            val = parse_indian_decimal(tot.grand_total_raw)
            if val is not None and tot.confidence >= min_confidence:
                grand_printed = val
                grand_ref = tot
                break
        if grand_printed is not None and grand_ref is not None:
            total_delta = (grand_printed - parsed_line_sum).copy_abs()
            if total_delta > Decimal("1.00"):
                ev = []
                if grand_ref.bbox is not None:
                    ev.append(
                        EvidenceRef(
                            doc_role="itemized_bill",
                            page_index=grand_ref.page_index,
                            line_index=None,
                            bbox=grand_ref.bbox,
                            excerpt=f"Printed Grand Total: Rs.{grand_printed} vs Line Sum: Rs.{parsed_line_sum}",
                        )
                    )
                findings.append(
                    AuditFinding(
                        id=f"total-p{grand_ref.page_index}",
                        category="total_mismatch",
                        title=f"Grand Total Difference (Page {grand_ref.page_index + 1})",
                        polite_question=(
                            f"The itemized lines add up to Rs.{parsed_line_sum}, whereas the printed grand total "
                            f"shows Rs.{grand_printed}. Could you clarify the Rs.{total_delta} difference?"
                        ),
                        explanation="Sum of extracted line items differs from the printed grand total.",
                        impact_inr=str(total_delta),
                        confidence=grand_ref.confidence,
                        evidence=ev,
                    )
                )

    seen_groups: dict[tuple[str, str, str], list[BillLineItem]] = defaultdict(list)
    for item in line_items:
        if item.confidence < min_confidence:
            continue
        amt = parse_indian_decimal(item.line_total_raw)
        if amt is None or amt <= Decimal("0.00"):
            continue
        norm = normalize_medical_text(item.raw_description)
        if not norm or _DOSE_SPLIT_CUE_RE.search(norm):
            continue
        date_key = (item.service_date or "undated").strip()
        seen_groups[(date_key, norm, str(amt))].append(item)

    for (date_key, _, amt_str), items in seen_groups.items():
        if len(items) < 2:
            continue
        first, second = items[0], items[1]
        dup_impact = (Decimal(amt_str) * Decimal(len(items) - 1)).quantize(
            _TWO_DP, rounding=ROUND_HALF_UP
        )
        findings.append(
            AuditFinding(
                id=f"dup-p{second.page_index}-l{second.line_index}",
                category="exact_duplicate",
                title=f"Possible Duplicate Entry ({first.raw_description})",
                polite_question=(
                    f"'{first.raw_description}' (Rs.{amt_str}) appears {len(items)} times on {date_key} "
                    f"(Pages {first.page_index + 1} and {second.page_index + 1}). Could you confirm if this "
                    "was administered separately or entered twice?"
                ),
                explanation="Identical item description, date, and amount billed multiple times.",
                impact_inr=str(dup_impact),
                confidence=min(first.confidence, second.confidence),
                evidence=[
                    EvidenceRef(
                        doc_role="itemized_bill",
                        page_index=first.page_index,
                        line_index=first.line_index,
                        bbox=first.bbox,
                        excerpt=first.raw_description,
                    ),
                    EvidenceRef(
                        doc_role="itemized_bill",
                        page_index=second.page_index,
                        line_index=second.line_index,
                        bbox=second.bbox,
                        excerpt=second.raw_description,
                    ),
                ],
            )
        )

    bill_total = _compute_total_bill_inr(line_items, printed_totals)
    return findings, bill_total
