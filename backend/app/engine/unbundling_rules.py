import re
from collections import defaultdict
from decimal import Decimal

from backend.app.db.seed_tariffs import normalize_medical_text
from backend.app.db.tariff_store import TariffIndex
from backend.app.engine.decimal_math import parse_indian_decimal
from backend.app.schemas.audit import AuditFinding, EvidenceRef
from backend.app.schemas.extraction import BillLineItem

_TOKEN_RE = re.compile(r"\b[a-z0-9]+\b")


def _contains_phrase(norm_text: str, phrase: str) -> bool:
    if " " in phrase:
        return re.search(rf"\b{re.escape(phrase)}\b", norm_text) is not None
    return phrase in _TOKEN_RE.findall(norm_text)


def explain_shorthand_codes(description: str, index: TariffIndex) -> list[str]:
    norm = normalize_medical_text(description)
    tokens = set(_TOKEN_RE.findall(norm))
    notes: list[str] = []
    for code, (meaning, summary) in index.shorthand_aliases.items():
        if code in tokens:
            notes.append(f"{code.upper()} = {meaning}: {summary}")
    return notes


def run_unbundling_checks(
    line_items: list[BillLineItem],
    index: TariffIndex,
    min_confidence: float = 0.72,
) -> list[AuditFinding]:
    findings: list[AuditFinding] = []
    by_date: dict[str, list[BillLineItem]] = defaultdict(list)

    for item in line_items:
        if item.confidence < min_confidence:
            continue
        date_key = (item.service_date or "same-visit").strip()
        by_date[date_key].append(item)

    for date_key, date_items in by_date.items():
        parent_items: list[tuple[str, BillLineItem, tuple[str, ...]]] = []
        for item in date_items:
            norm = normalize_medical_text(item.raw_description)
            for parent_key, children in index.lab_panel_hierarchy.items():
                if _contains_phrase(norm, parent_key):
                    parent_items.append((parent_key, item, children))

        if not parent_items:
            continue

        flagged_children: set[tuple[int, int]] = set()
        for parent_key, parent_item, child_terms in parent_items:
            for item in date_items:
                if (item.page_index, item.line_index) == (
                    parent_item.page_index,
                    parent_item.line_index,
                ):
                    continue
                if (item.page_index, item.line_index) in flagged_children:
                    continue
                norm = normalize_medical_text(item.raw_description)
                # Skip if this line itself is another parent panel rather than a sub-test.
                if _contains_phrase(norm, parent_key):
                    continue
                if any(_contains_phrase(norm, child) for child in child_terms):
                    flagged_children.add((item.page_index, item.line_index))
                    amt = parse_indian_decimal(item.line_total_raw) or Decimal("0.00")
                    findings.append(
                        AuditFinding(
                            id=f"unbundle-p{item.page_index}-l{item.line_index}",
                            category="lab_unbundling",
                            title=f"Possible Panel Overlap ({item.raw_description} with {parent_key.upper()})",
                            polite_question=(
                                f"On {date_key}, both '{parent_item.raw_description}' (Page {parent_item.page_index + 1}, "
                                f"Line {parent_item.line_index}) and '{item.raw_description}' (Page {item.page_index + 1}, "
                                f"Line {item.line_index}) are billed separately. Could you confirm if "
                                f"'{item.raw_description}' is already covered inside the {parent_key.upper()} panel?"
                            ),
                            explanation=(
                                f"{item.raw_description} is normally included within a {parent_key.upper()} panel "
                                "when ordered on the same date."
                            ),
                            impact_inr=str(amt),
                            confidence=min(parent_item.confidence, item.confidence),
                            evidence=[
                                EvidenceRef(
                                    doc_role="itemized_bill",
                                    page_index=parent_item.page_index,
                                    line_index=parent_item.line_index,
                                    bbox=parent_item.bbox,
                                    excerpt=parent_item.raw_description,
                                ),
                                EvidenceRef(
                                    doc_role="itemized_bill",
                                    page_index=item.page_index,
                                    line_index=item.line_index,
                                    bbox=item.bbox,
                                    excerpt=item.raw_description,
                                ),
                            ],
                        )
                    )

    return findings
