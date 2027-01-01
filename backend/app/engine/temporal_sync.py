import re
from datetime import date, datetime
from decimal import Decimal

from backend.app.engine.decimal_math import parse_indian_decimal
from backend.app.schemas.audit import AuditFinding, EvidenceRef
from backend.app.schemas.extraction import BillLineItem, ClinicalMilestone, ClinicalTimeline

_DATE_PATTERNS = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d")
_ICU_KEYWORDS = re.compile(r"\b(?:icu|intensive care|critical care|nicu)\b", re.IGNORECASE)
_DEVICE_KEYWORDS = ("ventilator", "catheter", "bipap", "cpap", "dialysis", "monitor")


def _parse_date_only(raw: str | None) -> date | None:
    if not raw:
        return None
    text = raw.strip()
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        pass
    token = text.split("T")[0].split()[0]
    for fmt in _DATE_PATTERNS:
        try:
            return datetime.strptime(token, fmt).date()
        except ValueError:
            continue
    return None


def _find_milestone(
    timeline: ClinicalTimeline,
    types: set[str],
) -> ClinicalMilestone | None:
    for m in timeline.milestones:
        if m.milestone_type in types:
            return m
    return None


def run_temporal_sync_checks(
    line_items: list[BillLineItem],
    timeline: ClinicalTimeline,
    min_confidence: float = 0.72,
) -> list[AuditFinding]:
    findings: list[AuditFinding] = []

    icu_out_date = _parse_date_only(timeline.icu_out_ts or timeline.ward_transfer_ts)
    transfer_milestone = _find_milestone(timeline, {"ward_transfer", "icu_out"})
    discharge_date = _parse_date_only(timeline.discharge_ts)
    discharge_milestone = _find_milestone(timeline, {"discharge"})

    for item in line_items:
        if item.confidence < min_confidence:
            continue
        item_date = _parse_date_only(item.service_date)
        if item_date is None:
            continue

        amt = parse_indian_decimal(item.line_total_raw) or Decimal("0.00")
        desc_lower = item.raw_description.lower()

        device_matched = False
        for milestone in timeline.milestones:
            if milestone.milestone_type != "device_removal" or not milestone.ward_or_device:
                continue
            removal_date = _parse_date_only(milestone.timestamp_iso)
            device_token = milestone.ward_or_device.lower().strip()
            if (
                removal_date is not None
                and item_date > removal_date
                and any(kw in desc_lower and kw in device_token for kw in _DEVICE_KEYWORDS)
            ):
                findings.append(
                    AuditFinding(
                        id=f"temp-dev-p{item.page_index}-l{item.line_index}",
                        category="temporal_device_mismatch",
                        title=f"Equipment Charge After Removal ({milestone.ward_or_device})",
                        polite_question=(
                            f"'{item.raw_description}' is billed on {item.service_date}, after the discharge "
                            f"summary notes {milestone.ward_or_device} removal on {removal_date.isoformat()}. "
                            "Could you confirm the discontinuation date?"
                        ),
                        explanation="Equipment rental billed after clinical removal date.",
                        impact_inr=str(amt),
                        confidence=min(item.confidence, milestone.confidence),
                        evidence=[
                            EvidenceRef(
                                doc_role="itemized_bill",
                                page_index=item.page_index,
                                line_index=item.line_index,
                                bbox=item.bbox,
                                excerpt=item.raw_description,
                            ),
                            EvidenceRef(
                                doc_role="discharge_summary",
                                page_index=milestone.page_index,
                                line_index=None,
                                bbox=milestone.bbox,
                                excerpt=milestone.source_quote,
                            ),
                        ],
                    )
                )
                device_matched = True
                break
        if device_matched:
            continue

        # Require at least +1 full calendar day after ICU exit/ward shift so transfer-day overlap never false-flags.
        if (
            icu_out_date is not None
            and (item.category == "icu_care" or _ICU_KEYWORDS.search(desc_lower))
            and item_date > icu_out_date
        ):
            ev = [
                EvidenceRef(
                    doc_role="itemized_bill",
                    page_index=item.page_index,
                    line_index=item.line_index,
                    bbox=item.bbox,
                    excerpt=f"{item.raw_description} ({item.service_date})",
                )
            ]
            if transfer_milestone is not None:
                ev.append(
                    EvidenceRef(
                        doc_role="discharge_summary",
                        page_index=transfer_milestone.page_index,
                        line_index=None,
                        bbox=transfer_milestone.bbox,
                        excerpt=transfer_milestone.source_quote,
                    )
                )
            findings.append(
                AuditFinding(
                    id=f"temp-icu-p{item.page_index}-l{item.line_index}",
                    category="temporal_ward_mismatch",
                    title=f"ICU Charge Dated After Ward Shift ({item.service_date})",
                    polite_question=(
                        f"Bill Page {item.page_index + 1}, Line {item.line_index} lists '{item.raw_description}' "
                        f"on {item.service_date}, whereas the discharge summary notes transfer out of ICU on "
                        f"{icu_out_date.isoformat()}. Could you check if ICU bed charges carried over by mistake?"
                    ),
                    explanation="ICU care line is dated after the documented ICU-to-ward transfer date.",
                    impact_inr=str(amt),
                    confidence=min(
                        item.confidence,
                        transfer_milestone.confidence if transfer_milestone else item.confidence,
                    ),
                    evidence=ev,
                )
            )
            continue

        if discharge_date is not None and item_date > discharge_date:
            ev = [
                EvidenceRef(
                    doc_role="itemized_bill",
                    page_index=item.page_index,
                    line_index=item.line_index,
                    bbox=item.bbox,
                    excerpt=f"{item.raw_description} ({item.service_date})",
                )
            ]
            if discharge_milestone is not None:
                ev.append(
                    EvidenceRef(
                        doc_role="discharge_summary",
                        page_index=discharge_milestone.page_index,
                        line_index=None,
                        bbox=discharge_milestone.bbox,
                        excerpt=discharge_milestone.source_quote,
                    )
                )
            findings.append(
                AuditFinding(
                    id=f"temp-disch-p{item.page_index}-l{item.line_index}",
                    category="temporal_ward_mismatch",
                    title=f"Charge Dated After Discharge ({item.service_date})",
                    polite_question=(
                        f"'{item.raw_description}' is dated {item.service_date}, after the discharge date "
                        f"{discharge_date.isoformat()}. Could you confirm whether this date was a clerical typo?"
                    ),
                    explanation="Itemized billing date occurs after the recorded discharge date.",
                    impact_inr=str(amt),
                    confidence=item.confidence,
                    evidence=ev,
                )
            )

    return findings
