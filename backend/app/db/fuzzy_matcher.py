import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from backend.app.db.seed_tariffs import normalize_medical_text
from backend.app.db.tariff_store import CghsRecord, NppaRecord, TariffIndex
from backend.app.schemas.audit import FacilityContext
from rapidfuzz import fuzz, process

_NON_SCHEDULED_GUARD_TERMS = (
    "syrup",
    "ointment",
    "cream",
    "gel",
    "glove",
    "gloves",
    "syringe only",
    "cotton",
    "gauze",
    "stop cock",
    "bandage",
)

_STENT_KEYWORDS = ("stent", "des", "bms", "coronary")
_IMPLANT_KEYWORDS = ("knee", "implant", "prosthesis")
_WORD_RE = re.compile(r"\b[a-z0-9]+\b")


@dataclass(frozen=True)
class TariffMatchResult:
    source_type: Literal["NPPA_STATUTORY", "CGHS_ADVISORY"]
    reference_code: str
    reference_name: str
    similarity_score: float
    reference_amount_inr: Decimal
    max_with_gst_inr: Decimal | None
    billed_unit_rate_inr: Decimal
    excess_inr: Decimal
    reference_note: str


_STENT_ALIASES = {
    "des": "drug eluting coronary stent bioresorbable",
    "bms": "bare metal coronary stent",
}


def _expand_for_matching(description: str, index: TariffIndex) -> str:
    norm = normalize_medical_text(description)
    tokens = _WORD_RE.findall(norm)
    expanded_tokens: list[str] = []
    for tok in tokens:
        if tok in _STENT_ALIASES:
            expanded_tokens.append(_STENT_ALIASES[tok])
        elif tok in index.shorthand_aliases:
            expanded_tokens.append(normalize_medical_text(index.shorthand_aliases[tok][0]))
        expanded_tokens.append(tok)
    return " ".join(expanded_tokens)


class RapidFuzzTariffMatcher:
    def __init__(self, index: TariffIndex, threshold: int = 82) -> None:
        self.index = index
        self.threshold = threshold

    def match_nppa(self, description: str, billed_unit_rate: Decimal) -> TariffMatchResult | None:
        norm = _expand_for_matching(description, self.index)
        if not norm or any(term in norm for term in _NON_SCHEDULED_GUARD_TERMS):
            return None

        best = process.extractOne(
            norm,
            self.index.nppa_names,
            scorer=fuzz.token_set_ratio,
            score_cutoff=self.threshold,
        )
        if best is None:
            return None
        _, score, idx = best
        record: NppaRecord = self.index.nppa_records[idx]

        if record.category == "CORONARY_STENT" and not any(k in norm for k in _STENT_KEYWORDS):
            return None
        if record.category == "KNEE_IMPLANT" and not any(k in norm for k in _IMPLANT_KEYWORDS):
            return None
        if record.category == "DPCO_DRUG":
            dosage_noise = {
                "tablet",
                "capsule",
                "injection",
                "infusion",
                "syrup",
                "powder",
                "solution",
                "cream",
                "ointment",
                "vial",
                "bottle",
                "pack",
                "suspension",
                "drops",
                "drop",
            }
            tokens = record.normalized_name.split()
            salt_token = next(
                (
                    tok
                    for tok in tokens
                    if len(tok) >= 4
                    and any(ch.isalpha() for ch in tok)
                    and tok not in dosage_noise
                ),
                tokens[0] if tokens else "",
            )
            norm_words = set(norm.split())
            if not salt_token or salt_token not in norm_words:
                return None
            if record.unit_label.lower() in {"1 ml", "1 gm"}:
                unit_hints = ("1 ml", "per ml", "1ml", "1 gm", "per gm", "1gm")
                if not any(hint in norm for hint in unit_hints):
                    return None

        max_allowed = record.max_with_gst()
        if billed_unit_rate <= max_allowed:
            return None

        excess = billed_unit_rate - max_allowed
        return TariffMatchResult(
            source_type="NPPA_STATUTORY",
            reference_code=record.item_code,
            reference_name=record.generic_name,
            similarity_score=float(score),
            reference_amount_inr=record.ceiling_price_inr,
            max_with_gst_inr=max_allowed,
            billed_unit_rate_inr=billed_unit_rate,
            excess_inr=excess,
            reference_note=(
                f"{record.dpco_notification_ref}: Rs.{record.ceiling_price_inr} "
                f"{record.unit_label} excl. {record.gst_applicable_pct}% GST "
                f"(max ~Rs.{max_allowed} incl. GST)"
            ),
        )

    def match_cghs_advisory(
        self,
        description: str,
        billed_unit_rate: Decimal,
        facility_context: FacilityContext,
    ) -> TariffMatchResult | None:
        norm = _expand_for_matching(description, self.index)
        if not norm:
            return None

        best = process.extractOne(
            norm,
            self.index.cghs_names,
            scorer=fuzz.token_set_ratio,
            score_cutoff=max(self.threshold, 84),
        )
        if best is None:
            return None
        _, score, idx = best
        record: CghsRecord = self.index.cghs_records[idx]
        ref_rate = record.adjusted_reference_rate(facility_context)

        # Suppress minor absolute price variations on routine labs/visits so clean private bills stay quiet.
        if billed_unit_rate <= (ref_rate * Decimal("2.00")) or (
            billed_unit_rate - ref_rate
        ) < Decimal("1000.00"):
            return None

        return TariffMatchResult(
            source_type="CGHS_ADVISORY",
            reference_code=record.cghs_code,
            reference_name=record.procedure_name,
            similarity_score=float(score),
            reference_amount_inr=ref_rate,
            max_with_gst_inr=None,
            billed_unit_rate_inr=billed_unit_rate,
            excess_inr=billed_unit_rate - ref_rate,
            reference_note=(
                f"Advisory public CGHS reference ({record.om_reference}, "
                f"Tier {facility_context.city_tier}): Rs.{ref_rate}"
            ),
        )
