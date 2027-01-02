from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from backend.app.db.models import CghsPackage, NppaCeiling
from backend.app.db.seed_tariffs import (
    LAB_PANEL_HIERARCHY,
    SHORTHAND_ALIASES,
    load_cghs_seed_rows,
    load_nppa_seed_rows,
    normalize_medical_text,
)
from backend.app.schemas.audit import FacilityContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

_TWO_DP = Decimal("0.01")


@dataclass(frozen=True)
class NppaRecord:
    item_code: str
    generic_name: str
    normalized_name: str
    category: str
    ceiling_price_inr: Decimal
    unit_label: str
    gst_applicable_pct: Decimal
    dpco_notification_ref: str

    def max_with_gst(self) -> Decimal:
        multiplier = Decimal("1.00") + (self.gst_applicable_pct / Decimal("100"))
        return (self.ceiling_price_inr * multiplier).quantize(_TWO_DP, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class CghsRecord:
    cghs_code: str
    procedure_name: str
    normalized_name: str
    specialty: str
    base_rate_tier_x_inr: Decimal
    tier_y_multiplier: Decimal
    tier_z_multiplier: Decimal
    non_nabh_discount_pct: Decimal
    ward_general_adj_pct: Decimal
    ward_private_adj_pct: Decimal
    om_reference: str

    def adjusted_reference_rate(self, ctx: FacilityContext) -> Decimal:
        rate = self.base_rate_tier_x_inr
        if ctx.city_tier == "Y":
            rate = rate * self.tier_y_multiplier
        elif ctx.city_tier == "Z":
            rate = rate * self.tier_z_multiplier

        if not ctx.is_nabh:
            rate = rate * (Decimal("1.00") - (self.non_nabh_discount_pct / Decimal("100")))

        if ctx.ward_category == "general":
            rate = rate * (Decimal("1.00") + (self.ward_general_adj_pct / Decimal("100")))
        elif ctx.ward_category == "private":
            rate = rate * (Decimal("1.00") + (self.ward_private_adj_pct / Decimal("100")))

        return rate.quantize(_TWO_DP, rounding=ROUND_HALF_UP)


class TariffIndex:
    """Read-only in-memory tariff index preloaded at startup for lock-free RapidFuzz lookups."""

    def __init__(
        self,
        nppa_records: tuple[NppaRecord, ...],
        cghs_records: tuple[CghsRecord, ...],
    ) -> None:
        self.nppa_records = nppa_records
        self.cghs_records = cghs_records
        self.shorthand_aliases = SHORTHAND_ALIASES
        self.lab_panel_hierarchy = LAB_PANEL_HIERARCHY
        self.nppa_names: tuple[str, ...] = tuple(r.normalized_name for r in nppa_records)
        self.cghs_names: tuple[str, ...] = tuple(r.normalized_name for r in cghs_records)

    @classmethod
    def from_seed_defaults(cls) -> "TariffIndex":
        default_om_ref = "F.No.5-16/CGHS(HQ)/HEC/2024(Part I) Oct 2025"
        nppa = tuple(
            NppaRecord(
                item_code=str(r["item_code"]),
                generic_name=str(r["generic_name"]),
                normalized_name=normalize_medical_text(str(r["generic_name"])),
                category=str(r["category"]),
                ceiling_price_inr=Decimal(str(r["ceiling_price_inr"])),
                unit_label=str(r["unit_label"]),
                gst_applicable_pct=Decimal(str(r["gst_applicable_pct"])),
                dpco_notification_ref=str(r["dpco_notification_ref"]),
            )
            for r in load_nppa_seed_rows()
        )
        cghs = tuple(
            CghsRecord(
                cghs_code=str(r["cghs_code"]),
                procedure_name=str(r["procedure_name"]),
                normalized_name=normalize_medical_text(str(r["procedure_name"])),
                specialty=str(r["specialty"]),
                base_rate_tier_x_inr=Decimal(str(r["base_rate_tier_x_inr"])),
                tier_y_multiplier=Decimal("0.900"),
                tier_z_multiplier=Decimal("0.800"),
                non_nabh_discount_pct=Decimal(str(r.get("non_nabh_discount_pct", "15.00"))),
                ward_general_adj_pct=Decimal("-5.00"),
                ward_private_adj_pct=Decimal("5.00"),
                om_reference=str(r.get("om_reference", default_om_ref)),
            )
            for r in load_cghs_seed_rows()
        )
        return cls(nppa_records=nppa, cghs_records=cghs)

    @classmethod
    async def load_from_db(cls, session: AsyncSession) -> "TariffIndex":
        nppa_rows = (await session.scalars(select(NppaCeiling).order_by(NppaCeiling.id))).all()
        cghs_rows = (await session.scalars(select(CghsPackage).order_by(CghsPackage.id))).all()
        if not nppa_rows or not cghs_rows:
            return cls.from_seed_defaults()

        nppa = tuple(
            NppaRecord(
                item_code=r.item_code,
                generic_name=r.generic_name,
                normalized_name=r.normalized_name,
                category=r.category,
                ceiling_price_inr=Decimal(str(r.ceiling_price_inr)),
                unit_label=r.unit_label,
                gst_applicable_pct=Decimal(str(r.gst_applicable_pct)),
                dpco_notification_ref=r.dpco_notification_ref,
            )
            for r in nppa_rows
        )
        cghs = tuple(
            CghsRecord(
                cghs_code=r.cghs_code,
                procedure_name=r.procedure_name,
                normalized_name=r.normalized_name,
                specialty=r.specialty,
                base_rate_tier_x_inr=Decimal(str(r.base_rate_tier_x_inr)),
                tier_y_multiplier=Decimal(str(r.tier_y_multiplier)),
                tier_z_multiplier=Decimal(str(r.tier_z_multiplier)),
                non_nabh_discount_pct=Decimal(str(r.non_nabh_discount_pct)),
                ward_general_adj_pct=Decimal(str(r.ward_general_adj_pct)),
                ward_private_adj_pct=Decimal(str(r.ward_private_adj_pct)),
                om_reference=r.om_reference,
            )
            for r in cghs_rows
        )
        return cls(nppa_records=nppa, cghs_records=cghs)
