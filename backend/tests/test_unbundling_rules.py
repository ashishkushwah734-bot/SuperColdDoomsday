from backend.app.db.tariff_store import TariffIndex
from backend.app.engine.unbundling_rules import explain_shorthand_codes, run_unbundling_checks
from backend.app.schemas.extraction import BillLineItem, BoundingBox2D

_BOX = BoundingBox2D(ymin=100, xmin=50, ymax=140, xmax=900)


def test_same_day_cbc_and_hb_unbundling_vs_different_day_repeat():
    index = TariffIndex.from_seed_defaults()
    items = [
        BillLineItem(
            page_index=0,
            line_index=1,
            raw_description="Complete Blood Count (CBC)",
            service_date="2026-11-10",
            category="diagnostic_lab",
            line_total_raw="350.00",
            bbox=_BOX,
            confidence=0.95,
        ),
        BillLineItem(
            page_index=0,
            line_index=2,
            raw_description="Hemoglobin (Hb) Estimation",
            service_date="2026-11-10",
            category="diagnostic_lab",
            line_total_raw="200.00",
            bbox=_BOX,
            confidence=0.95,
        ),
        # Repeat standalone Hb two days later is valid monitoring, not unbundling.
        BillLineItem(
            page_index=0,
            line_index=3,
            raw_description="Hemoglobin (Hb) Re-check",
            service_date="2026-11-12",
            category="diagnostic_lab",
            line_total_raw="200.00",
            bbox=_BOX,
            confidence=0.95,
        ),
    ]

    findings = run_unbundling_checks(items, index)
    assert len(findings) == 1
    assert findings[0].category == "lab_unbundling"
    assert findings[0].impact_inr == "200.00"


def test_shorthand_expansion_avoids_substring_false_hits():
    index = TariffIndex.from_seed_defaults()
    notes = explain_shorthand_codes("CSSD Sterile Pack and RMO Visit", index)
    assert any("Central Sterile Services Department" in n for n in notes)
    assert any("Resident Medical Officer" in n for n in notes)
    assert explain_shorthand_codes("Bottle of Water", index) == []
