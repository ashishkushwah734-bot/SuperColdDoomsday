from decimal import Decimal
import uuid

from backend.app.db.fuzzy_matcher import RapidFuzzTariffMatcher
from backend.app.db.tariff_store import TariffIndex
from backend.app.engine.decimal_math import parse_indian_decimal, run_decimal_math_checks
from backend.app.engine.question_sheet import build_question_sheet, sanitize_low_liability_text
from backend.app.engine.temporal_sync import run_temporal_sync_checks
from backend.app.engine.unbundling_rules import explain_shorthand_codes, run_unbundling_checks
from backend.app.schemas.audit import (
    AuditFinding,
    AuditLineSummary,
    AuditReportResponse,
    EvidenceRef,
    FacilityContext,
    PageProgressItem,
)
from backend.app.schemas.extraction import ExtractedPacket


def reconcile_packet(
    job_id: uuid.UUID,
    packet: ExtractedPacket,
    page_items: list[PageProgressItem],
    facility_context: FacilityContext,
    tariff_index: TariffIndex,
    min_confidence: float = 0.72,
    rapidfuzz_threshold: int = 82,
    ttl_seconds_remaining: int = 86400,
) -> AuditReportResponse:
    quality_by_page = {p.page_index: p.quality_ok for p in page_items}

    # Gate out line items extracted from blurry/low-confidence pages to protect clean-bill specificity.
    gated_lines = []
    suppressed_count = 0
    for item in packet.line_items:
        page_ok = quality_by_page.get(item.page_index, True)
        if not page_ok or item.confidence < min_confidence:
            suppressed_count += 1
            continue
        gated_lines.append(item)

    math_findings, bill_total_inr = run_decimal_math_checks(
        gated_lines,
        packet.printed_totals,
        min_confidence=min_confidence,
    )
    temporal_findings = run_temporal_sync_checks(
        gated_lines,
        packet.clinical_timeline,
        min_confidence=min_confidence,
    )
    unbundling_findings = run_unbundling_checks(
        gated_lines,
        tariff_index,
        min_confidence=min_confidence,
    )

    matcher = RapidFuzzTariffMatcher(tariff_index, threshold=rapidfuzz_threshold)
    tariff_findings: list[AuditFinding] = []
    for item in gated_lines:
        unit_rate = parse_indian_decimal(item.unit_rate_raw)
        if unit_rate is None:
            qty = parse_indian_decimal(item.qty_raw)
            line_tot = parse_indian_decimal(item.line_total_raw)
            if qty and qty > Decimal("0.00") and line_tot:
                unit_rate = (line_tot / qty).quantize(Decimal("0.01"))
        if unit_rate is None or unit_rate <= Decimal("0.00"):
            continue

        nppa_match = matcher.match_nppa(item.raw_description, unit_rate)
        if nppa_match is not None:
            qty = parse_indian_decimal(item.qty_raw) or Decimal("1.00")
            total_excess = (nppa_match.excess_inr * qty).quantize(Decimal("0.01"))
            tariff_findings.append(
                AuditFinding(
                    id=f"nppa-p{item.page_index}-l{item.line_index}",
                    category="nppa_statutory_check",
                    title=f"NPPA Price Cap Check ({nppa_match.reference_name})",
                    polite_question=(
                        f"Page {item.page_index + 1}, Line {item.line_index} bills '{item.raw_description}' "
                        f"at Rs.{unit_rate} per unit. Under {nppa_match.reference_note}, could you share the "
                        "batch/MRP breakup and GST split for this item?"
                    ),
                    explanation=nppa_match.reference_note,
                    impact_inr=str(total_excess),
                    confidence=min(item.confidence, nppa_match.similarity_score / 100.0),
                    is_statutory_nppa=True,
                    is_advisory_cghs=False,
                    evidence=[
                        EvidenceRef(
                            doc_role="itemized_bill",
                            page_index=item.page_index,
                            line_index=item.line_index,
                            bbox=item.bbox,
                            excerpt=item.raw_description,
                        )
                    ],
                )
            )
            continue

        cghs_match = matcher.match_cghs_advisory(item.raw_description, unit_rate, facility_context)
        if cghs_match is not None:
            tariff_findings.append(
                AuditFinding(
                    id=f"cghs-p{item.page_index}-l{item.line_index}",
                    category="cghs_advisory_reference",
                    title=f"Reference Rate Context ({cghs_match.reference_name})",
                    polite_question=(
                        f"'{item.raw_description}' is billed at Rs.{unit_rate}. As an advisory public baseline, "
                        f"{cghs_match.reference_note}. Could you share what package inclusions are covered in this charge?"
                    ),
                    explanation="Advisory public CGHS benchmark provided for context only; private hospital tariffs may vary.",
                    impact_inr="0.00",
                    confidence=min(item.confidence, cghs_match.similarity_score / 100.0),
                    is_statutory_nppa=False,
                    is_advisory_cghs=True,
                    evidence=[
                        EvidenceRef(
                            doc_role="itemized_bill",
                            page_index=item.page_index,
                            line_index=item.line_index,
                            bbox=item.bbox,
                            excerpt=item.raw_description,
                        )
                    ],
                )
            )

    raw_findings = [*math_findings, *temporal_findings, *unbundling_findings, *tariff_findings]
    sanitized_findings: list[AuditFinding] = []
    seen_ids: set[str] = set()
    for f in raw_findings:
        if f.id in seen_ids:
            continue
        seen_ids.add(f.id)
        sanitized_findings.append(
            f.model_copy(
                update={
                    "title": sanitize_low_liability_text(f.title),
                    "polite_question": sanitize_low_liability_text(f.polite_question),
                    "explanation": sanitize_low_liability_text(f.explanation),
                }
            )
        )

    flagged_amount = sum(
        (Decimal(f.impact_inr) for f in sanitized_findings if not f.is_advisory_cghs),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))

    question_sheet = build_question_sheet(job_id, bill_total_inr, sanitized_findings)

    line_summaries: list[AuditLineSummary] = []
    for item in packet.line_items:
        shorthand_notes = explain_shorthand_codes(item.raw_description, tariff_index)
        desc_display = item.raw_description
        if shorthand_notes:
            desc_display = f"{item.raw_description} ({shorthand_notes[0]})"
        line_summaries.append(
            AuditLineSummary(
                page_index=item.page_index,
                line_index=item.line_index,
                description=desc_display,
                service_date=item.service_date,
                category=item.category,
                qty=item.qty_raw,
                unit_rate=item.unit_rate_raw,
                line_total=item.line_total_raw,
                bbox=item.bbox,
                confidence=item.confidence,
            )
        )

    return AuditReportResponse(
        job_id=job_id,
        status="completed",
        facility_context=facility_context,
        bill_total_inr=str(bill_total_inr),
        flagged_amount_inr=str(flagged_amount),
        suppressed_low_confidence_count=suppressed_count,
        pages=page_items,
        findings=sanitized_findings,
        line_items=line_summaries,
        question_sheet=question_sheet,
        ttl_seconds_remaining=ttl_seconds_remaining,
    )
