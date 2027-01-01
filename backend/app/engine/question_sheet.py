from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import re
import uuid

from backend.app.schemas.audit import (
    AuditFinding,
    QuestionSheetItem,
    QuestionSheetResponse,
)

_FORBIDDEN_WORDS_RE = re.compile(
    r"\b(?:fraud|fraudulent|scam|scammed|illegal|illegally|overcharge|overcharged|overcharging|malpractice|cheating|cheat|loot|extortion)\b",
    re.IGNORECASE,
)

_CATEGORY_WEIGHT: dict[str, int] = {
    "arithmetic_mismatch": 100,
    "total_mismatch": 95,
    "temporal_ward_mismatch": 90,
    "temporal_device_mismatch": 88,
    "exact_duplicate": 85,
    "nppa_statutory_check": 80,
    "lab_unbundling": 72,
    "cghs_advisory_reference": 40,
}

_TWO_DP = Decimal("0.01")


def sanitize_low_liability_text(text: str) -> str:
    if not _FORBIDDEN_WORDS_RE.search(text):
        return text
    cleaned = _FORBIDDEN_WORDS_RE.sub("billing discrepancy", text)
    return cleaned


def build_question_sheet(
    job_id: uuid.UUID,
    bill_total_inr: Decimal,
    findings: list[AuditFinding],
    max_questions: int = 5,
) -> QuestionSheetResponse:
    flagged_total = sum((Decimal(f.impact_inr) for f in findings), Decimal("0.00")).quantize(
        _TWO_DP, rounding=ROUND_HALF_UP
    )

    if not findings:
        return QuestionSheetResponse(
            job_id=job_id,
            generated_at=datetime.now(timezone.utc).isoformat(),
            bill_total_inr=str(bill_total_inr.quantize(_TWO_DP, rounding=ROUND_HALF_UP)),
            flagged_total_inr="0.00",
            top_questions=[],
            clean_bill_summary=(
                "All checked quantities, rates, subtotals, dates, and statutory reference items "
                "look consistent. Keep a copy of your itemized receipt and discharge summary for your records."
            ),
        )

    ranked = sorted(
        findings,
        key=lambda f: (
            _CATEGORY_WEIGHT.get(f.category, 50),
            Decimal(f.impact_inr),
            f.confidence,
        ),
        reverse=True,
    )

    top_items: list[QuestionSheetItem] = []
    for idx, finding in enumerate(ranked[:max_questions], start=1):
        if finding.evidence:
            ev = finding.evidence[0]
            line_part = f", Line {ev.line_index}" if ev.line_index is not None else ""
            doc_label = "Discharge Summary" if ev.doc_role == "discharge_summary" else "Bill"
            citation = f"{doc_label} Page {ev.page_index + 1}{line_part}"
        else:
            citation = "Bill Summary"

        top_items.append(
            QuestionSheetItem(
                rank=idx,
                finding_id=finding.id,
                heading=sanitize_low_liability_text(finding.title),
                question_text=sanitize_low_liability_text(finding.polite_question),
                citation_label=citation,
                amount_in_question_inr=finding.impact_inr,
                is_statutory_nppa=finding.is_statutory_nppa,
                is_advisory_cghs=finding.is_advisory_cghs,
            )
        )

    return QuestionSheetResponse(
        job_id=job_id,
        generated_at=datetime.now(timezone.utc).isoformat(),
        bill_total_inr=str(bill_total_inr.quantize(_TWO_DP, rounding=ROUND_HALF_UP)),
        flagged_total_inr=str(flagged_total),
        top_questions=top_items,
        clean_bill_summary=None,
    )
