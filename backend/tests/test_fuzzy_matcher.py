from decimal import Decimal

from backend.app.db.fuzzy_matcher import RapidFuzzTariffMatcher
from backend.app.db.tariff_store import TariffIndex
from backend.app.schemas.audit import FacilityContext


def test_nppa_and_cghs_matching_precision_and_guards():
    index = TariffIndex.from_seed_defaults()
    matcher = RapidFuzzTariffMatcher(index, threshold=82)

    stent = matcher.match_nppa("DES CORONARY STENT XIENCE 3.0MM", Decimal("65000.00"))
    assert stent is not None
    assert stent.source_type == "NPPA_STATUTORY"
    assert stent.reference_code == "NPPA-STENT-DES"

    # Non-scheduled consumable sharing vague terms must NEVER trigger NPPA cap alert.
    non_sched = matcher.match_nppa("Sterile Dressing Cotton Gloves", Decimal("450.00"))
    assert non_sched is None

    # Routine Rs.350 CBC must NOT emit noisy CGHS advisory flag.
    routine_cbc = matcher.match_cghs_advisory(
        "Complete Blood Count CBC",
        Decimal("350.00"),
        FacilityContext(),
    )
    assert routine_cbc is None

    # Large surgical variance surfaces advisory reference only.
    high_chole = matcher.match_cghs_advisory(
        "Laparoscopic Cholecystectomy Package",
        Decimal("72000.00"),
        FacilityContext(city_tier="X", is_nabh=True, ward_category="semi_private"),
    )
    assert high_chole is not None
    assert high_chole.source_type == "CGHS_ADVISORY"

    # Expanded DPCO catalog: catches overcharge on 6-Mercaptopurine while avoiding false hits on unrelated 50mg tablets or multi-ml vials.
    dpco_tab = matcher.match_nppa("Tab 6-Mercaptopurine 50mg", Decimal("45.00"))
    assert dpco_tab is not None
    assert dpco_tab.reference_code == "NPPA-DPCO-ANTI-CANCER-002"

    unrelated_50mg = matcher.match_nppa("Tab Multivitamin 50mg", Decimal("45.00"))
    assert unrelated_50mg is None

    vial_skip = matcher.match_nppa("Inj 5-Fluorouracil 250mg 5ml Vial", Decimal("10.45"))
    assert vial_skip is None

    per_ml_flag = matcher.match_nppa("5-Fluorouracil per ml Injection", Decimal("25.00"))
    assert per_ml_flag is not None
    assert per_ml_flag.reference_code == "NPPA-DPCO-ANTI-CANCER-001"
