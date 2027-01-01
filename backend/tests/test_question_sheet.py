from decimal import Decimal
import uuid

from backend.app.engine.question_sheet import build_question_sheet, sanitize_low_liability_text
from backend.app.schemas.audit import AuditFinding, EvidenceRef
from backend.app.schemas.extraction import BoundingBox2D

_BOX = BoundingBox2D(ymin=100, xmin=50, ymax=140, xmax=900)


def test_banned_accusatory_vocabulary_is_sanitized():
    dirty = "This bill is illegal fraud and scam overcharged by the clinic."
    cleaned = sanitize_low_liability_text(dirty)
    for forbidden in ("fraud", "scam", "illegal", "overcharged"):
        assert forbidden not in cleaned.lower()


def test_question_sheet_caps_top_five_and_handles_clean_bill():
    job_id = uuid.uuid4()
    clean_sheet = build_question_sheet(job_id, Decimal("12000.00"), [])
    assert clean_sheet.top_questions == []
    assert clean_sheet.clean_bill_summary is not None

    findings = [
        AuditFinding(
            id=f"f-{i}",
            category="arithmetic_mismatch",
            title=f"Item {i}",
            polite_question=f"Could you confirm line {i}?",
            explanation="Mismatch",
            impact_inr=f"{100 + i}.00",
            confidence=0.95,
            evidence=[
                EvidenceRef(
                    doc_role="itemized_bill",
                    page_index=0,
                    line_index=i,
                    bbox=_BOX,
                    excerpt=f"Item {i}",
                )
            ],
        )
        for i in range(1, 9)
    ]
    sheet = build_question_sheet(job_id, Decimal("25000.00"), findings, max_questions=5)
    assert len(sheet.top_questions) == 5
    assert sheet.top_questions[0].rank == 1
