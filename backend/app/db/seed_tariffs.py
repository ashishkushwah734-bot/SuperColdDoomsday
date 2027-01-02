import json
import re
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from backend.app.db.models import CghsPackage, NppaCeiling
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

_CLEAN_RE = re.compile(r"[^a-z0-9\s]+")
_SPACE_RE = re.compile(r"\s+")


def normalize_medical_text(text: str) -> str:
    lowered = text.lower().strip()
    cleaned = _CLEAN_RE.sub(" ", lowered)
    return _SPACE_RE.sub(" ", cleaned).strip()


SHORTHAND_ALIASES: dict[str, tuple[str, str]] = {
    "cssd": (
        "Central Sterile Services Department",
        "Charges for sterilized surgical instruments, trays, and autoclave packs.",
    ),
    "rmo": (
        "Resident Medical Officer",
        "Daily duty doctor observation and round fee billed by the nursing home.",
    ),
    "ot": (
        "Operation Theatre",
        "Surgical room facility, table, and theatre equipment usage charge.",
    ),
    "icu": (
        "Intensive Care Unit",
        "Critical care bed, continuous monitoring, and nursing care charge.",
    ),
    "nicu": (
        "Neonatal Intensive Care Unit",
        "Newborn critical care unit bed and monitoring charge.",
    ),
    "cbc": (
        "Complete Blood Count",
        "Standard haematology panel covering Hb, TLC, DLC, RBC, and Platelets.",
    ),
    "lft": (
        "Liver Function Test",
        "Panel covering Bilirubin, SGOT (AST), SGPT (ALT), ALP, and serum proteins.",
    ),
    "rft": (
        "Renal Function Test",
        "Kidney panel covering Blood Urea, Serum Creatinine, and Electrolytes.",
    ),
    "kft": (
        "Kidney Function Test",
        "Kidney panel covering Blood Urea, Serum Creatinine, and Electrolytes.",
    ),
}


LAB_PANEL_HIERARCHY: dict[str, tuple[str, ...]] = {
    "cbc": ("hb", "hemoglobin", "haemoglobin", "tlc", "wbc", "dlc", "platelet", "platelets", "pcv"),
    "complete blood count": (
        "hb",
        "hemoglobin",
        "haemoglobin",
        "tlc",
        "wbc",
        "dlc",
        "platelet",
        "platelets",
        "pcv",
    ),
    "lft": ("sgot", "sgpt", "ast", "alt", "bilirubin", "alkaline phosphatase", "alp", "albumin"),
    "liver function test": ("sgot", "sgpt", "ast", "alt", "bilirubin", "alp", "albumin"),
    "rft": ("urea", "blood urea", "creatinine", "serum creatinine", "uric acid", "bun"),
    "kft": ("urea", "blood urea", "creatinine", "serum creatinine", "uric acid", "bun"),
    "lipid profile": ("cholesterol", "triglyceride", "triglycerides", "hdl", "ldl", "vldl"),
}


SEED_NPPA_CEILINGS: list[dict[str, object]] = [
    {
        "item_code": "NPPA-STENT-BMS",
        "generic_name": "Bare Metal Coronary Stent",
        "category": "CORONARY_STENT",
        "ceiling_price_inr": Decimal("10762.15"),
        "unit_label": "per stent",
        "gst_applicable_pct": Decimal("5.00"),
        "dpco_notification_ref": "NPPA S.O. 1468(E) WPI Revision",
        "effective_date": "2025-04-01",
    },
    {
        "item_code": "NPPA-STENT-DES",
        "generic_name": "Drug Eluting Coronary Stent (DES / Bioresorbable)",
        "category": "CORONARY_STENT",
        "ceiling_price_inr": Decimal("39186.03"),
        "unit_label": "per stent",
        "gst_applicable_pct": Decimal("5.00"),
        "dpco_notification_ref": "NPPA S.O. 1468(E) WPI Revision",
        "effective_date": "2025-04-01",
    },
    {
        "item_code": "NPPA-KNEE-PRIMARY-COBALT",
        "generic_name": "Primary Knee Replacement Implant System (Cobalt Chromium)",
        "category": "KNEE_IMPLANT",
        "ceiling_price_inr": Decimal("62250.00"),
        "unit_label": "per implant system",
        "gst_applicable_pct": Decimal("5.00"),
        "dpco_notification_ref": "NPPA Para 19 Knee Implant Ceiling",
        "effective_date": "2024-09-15",
    },
    {
        "item_code": "NPPA-KNEE-TITANIUM",
        "generic_name": "Primary Knee Implant System (Titanium / Oxidized Zirconium)",
        "category": "KNEE_IMPLANT",
        "ceiling_price_inr": Decimal("84500.00"),
        "unit_label": "per implant system",
        "gst_applicable_pct": Decimal("5.00"),
        "dpco_notification_ref": "NPPA Para 19 Knee Implant Ceiling",
        "effective_date": "2024-09-15",
    },
    {
        "item_code": "NPPA-DRUG-CEFTRIAXONE-1G",
        "generic_name": "Ceftriaxone 1g Injection",
        "category": "DPCO_DRUG",
        "ceiling_price_inr": Decimal("59.20"),
        "unit_label": "per vial",
        "gst_applicable_pct": Decimal("12.00"),
        "dpco_notification_ref": "DPCO Schedule-I NLEM Ceiling",
        "effective_date": "2025-04-01",
    },
    {
        "item_code": "NPPA-DRUG-PIPERACILLIN-45",
        "generic_name": "Piperacillin 4g + Tazobactam 0.5g Injection",
        "category": "DPCO_DRUG",
        "ceiling_price_inr": Decimal("231.40"),
        "unit_label": "per vial",
        "gst_applicable_pct": Decimal("12.00"),
        "dpco_notification_ref": "DPCO Schedule-I NLEM Ceiling",
        "effective_date": "2025-04-01",
    },
    {
        "item_code": "NPPA-DRUG-MEROPENEM-1G",
        "generic_name": "Meropenem 1g Injection",
        "category": "DPCO_DRUG",
        "ceiling_price_inr": Decimal("889.60"),
        "unit_label": "per vial",
        "gst_applicable_pct": Decimal("12.00"),
        "dpco_notification_ref": "DPCO Schedule-I NLEM Ceiling",
        "effective_date": "2025-04-01",
    },
    {
        "item_code": "NPPA-DRUG-ENOXAPARIN-40",
        "generic_name": "Enoxaparin 40mg Prefilled Syringe",
        "category": "DPCO_DRUG",
        "ceiling_price_inr": Decimal("412.50"),
        "unit_label": "per syringe",
        "gst_applicable_pct": Decimal("12.00"),
        "dpco_notification_ref": "DPCO Schedule-I NLEM Ceiling",
        "effective_date": "2025-04-01",
    },
    {
        "item_code": "NPPA-DRUG-PARACETAMOL-IV",
        "generic_name": "Paracetamol 1000mg / 100ml IV Infusion",
        "category": "DPCO_DRUG",
        "ceiling_price_inr": Decimal("210.00"),
        "unit_label": "per 100ml bottle",
        "gst_applicable_pct": Decimal("12.00"),
        "dpco_notification_ref": "DPCO Schedule-I NLEM Ceiling",
        "effective_date": "2025-04-01",
    },
    {
        "item_code": "NPPA-DRUG-PANTOPRAZOLE-IV",
        "generic_name": "Pantoprazole 40mg Injection",
        "category": "DPCO_DRUG",
        "ceiling_price_inr": Decimal("52.30"),
        "unit_label": "per vial",
        "gst_applicable_pct": Decimal("12.00"),
        "dpco_notification_ref": "DPCO Schedule-I NLEM Ceiling",
        "effective_date": "2025-04-01",
    },
]


SEED_CGHS_PACKAGES: list[dict[str, object]] = [
    {
        "cghs_code": "CGHS-WARD-GEN",
        "procedure_name": "General Ward Bed Charges Per Day",
        "specialty": "Inpatient Room",
        "base_rate_tier_x_inr": Decimal("1500.00"),
    },
    {
        "cghs_code": "CGHS-WARD-SEMI",
        "procedure_name": "Semi-Private Ward Bed Charges Per Day",
        "specialty": "Inpatient Room",
        "base_rate_tier_x_inr": Decimal("3000.00"),
    },
    {
        "cghs_code": "CGHS-ICU-DAY",
        "procedure_name": "ICU Bed With Multi-Parameter Monitoring Per Day",
        "specialty": "Critical Care",
        "base_rate_tier_x_inr": Decimal("5400.00"),
    },
    {
        "cghs_code": "CGHS-VENT-DAY",
        "procedure_name": "Ventilator Support Charges Per Day",
        "specialty": "Critical Care",
        "base_rate_tier_x_inr": Decimal("2500.00"),
    },
    {
        "cghs_code": "CGHS-CARD-CAG",
        "procedure_name": "Coronary Angiography (CAG)",
        "specialty": "Cardiology",
        "base_rate_tier_x_inr": Decimal("14500.00"),
    },
    {
        "cghs_code": "CGHS-CARD-PTCA",
        "procedure_name": "Coronary Angioplasty (PTCA) Single Stent Procedure",
        "specialty": "Cardiology",
        "base_rate_tier_x_inr": Decimal("57500.00"),
    },
    {
        "cghs_code": "CGHS-SURG-LAP-CHOLE",
        "procedure_name": "Laparoscopic Cholecystectomy",
        "specialty": "General Surgery",
        "base_rate_tier_x_inr": Decimal("26500.00"),
    },
    {
        "cghs_code": "CGHS-SURG-APPEN",
        "procedure_name": "Laparoscopic Appendicectomy",
        "specialty": "General Surgery",
        "base_rate_tier_x_inr": Decimal("22000.00"),
    },
    {
        "cghs_code": "CGHS-OBG-LSCS",
        "procedure_name": "Caesarean Section (LSCS)",
        "specialty": "Obstetrics",
        "base_rate_tier_x_inr": Decimal("21000.00"),
    },
    {
        "cghs_code": "CGHS-DIALYSIS",
        "procedure_name": "Haemodialysis Session",
        "specialty": "Nephrology",
        "base_rate_tier_x_inr": Decimal("1950.00"),
    },
    {
        "cghs_code": "CGHS-LAB-CBC",
        "procedure_name": "Complete Blood Count (CBC)",
        "specialty": "Pathology",
        "base_rate_tier_x_inr": Decimal("180.00"),
    },
    {
        "cghs_code": "CGHS-LAB-LFT",
        "procedure_name": "Liver Function Test (LFT)",
        "specialty": "Biochemistry",
        "base_rate_tier_x_inr": Decimal("350.00"),
    },
    {
        "cghs_code": "CGHS-LAB-RFT",
        "procedure_name": "Renal Function Test (RFT / KFT)",
        "specialty": "Biochemistry",
        "base_rate_tier_x_inr": Decimal("320.00"),
    },
    {
        "cghs_code": "CGHS-RAD-CT-CHEST",
        "procedure_name": "CT Scan Chest Plain / HRCT",
        "specialty": "Radiology",
        "base_rate_tier_x_inr": Decimal("2800.00"),
    },
    {
        "cghs_code": "CGHS-RAD-MRI-BRAIN",
        "procedure_name": "MRI Brain Plain",
        "specialty": "Radiology",
        "base_rate_tier_x_inr": Decimal("4200.00"),
    },
    {
        "cghs_code": "CGHS-RMO-VISIT",
        "procedure_name": "Specialist / RMO Consultation Visit",
        "specialty": "Consultation",
        "base_rate_tier_x_inr": Decimal("450.00"),
    },
]


_DATA_DIR = Path(__file__).resolve().parent / "data"


@lru_cache(maxsize=1)
def load_nppa_seed_rows() -> tuple[dict[str, object], ...]:
    merged: list[dict[str, object]] = list(SEED_NPPA_CEILINGS)
    seen_codes = {str(item["item_code"]) for item in merged}
    catalog_path = _DATA_DIR / "nppa_ceilings.json"
    if catalog_path.is_file():
        extra = json.loads(catalog_path.read_text(encoding="utf-8"))
        for row in extra:
            code = str(row["item_code"])
            if code not in seen_codes:
                seen_codes.add(code)
                merged.append(row)
    return tuple(merged)


@lru_cache(maxsize=1)
def load_cghs_seed_rows() -> tuple[dict[str, object], ...]:
    merged: list[dict[str, object]] = list(SEED_CGHS_PACKAGES)
    seen_codes = {str(item["cghs_code"]) for item in merged}
    catalog_path = _DATA_DIR / "cghs_packages.json"
    if catalog_path.is_file():
        extra = json.loads(catalog_path.read_text(encoding="utf-8"))
        for row in extra:
            code = str(row["cghs_code"])
            if code not in seen_codes:
                seen_codes.add(code)
                merged.append(row)
    return tuple(merged)


async def seed_tariff_tables(session: AsyncSession) -> tuple[int, int]:
    """Idempotently inserts NPPA ceiling and CGHS package baseline rows."""
    default_om_ref = "F.No.5-16/CGHS(HQ)/HEC/2024(Part I) Oct 2025"

    existing_nppa_codes = set((await session.scalars(select(NppaCeiling.item_code))).all())
    existing_cghs_codes = set((await session.scalars(select(CghsPackage.cghs_code))).all())

    new_nppa: list[NppaCeiling] = []
    for row in load_nppa_seed_rows():
        code = str(row["item_code"])
        if code in existing_nppa_codes:
            continue
        existing_nppa_codes.add(code)
        new_nppa.append(
            NppaCeiling(
                item_code=code,
                generic_name=str(row["generic_name"])[:255],
                normalized_name=normalize_medical_text(str(row["generic_name"]))[:255],
                category=str(row["category"])[:64],
                ceiling_price_inr=Decimal(str(row["ceiling_price_inr"])),
                unit_label=str(row["unit_label"])[:64],
                gst_applicable_pct=Decimal(str(row["gst_applicable_pct"])),
                dpco_notification_ref=str(row["dpco_notification_ref"])[:128],
                effective_date=str(row["effective_date"])[:32],
            )
        )

    new_cghs: list[CghsPackage] = []
    for row in load_cghs_seed_rows():
        code = str(row["cghs_code"])
        if code in existing_cghs_codes:
            continue
        existing_cghs_codes.add(code)
        new_cghs.append(
            CghsPackage(
                cghs_code=code,
                procedure_name=str(row["procedure_name"])[:255],
                normalized_name=normalize_medical_text(str(row["procedure_name"]))[:255],
                specialty=str(row["specialty"])[:128],
                base_rate_tier_x_inr=Decimal(str(row["base_rate_tier_x_inr"])),
                non_nabh_discount_pct=Decimal(str(row.get("non_nabh_discount_pct", "15.00"))),
                om_reference=str(row.get("om_reference", default_om_ref))[:128],
            )
        )

    if new_nppa:
        session.add_all(new_nppa)
    if new_cghs:
        session.add_all(new_cghs)
    if new_nppa or new_cghs:
        await session.commit()
    return len(new_nppa), len(new_cghs)
