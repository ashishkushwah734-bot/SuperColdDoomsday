from decimal import Decimal

from backend.app.core.config import Settings
from backend.app.db.seed_tariffs import seed_tariff_tables
from backend.app.db.session import DatabaseManager
from backend.app.db.tariff_store import TariffIndex
from backend.app.schemas.audit import FacilityContext


async def test_tariff_seeding_idempotency_and_cghs_adjustments(tmp_path):
    cfg = Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{(tmp_path / 'tariffs.db').as_posix()}",
    )
    dm = DatabaseManager(cfg)
    await dm.create_tables()

    async with dm.session_factory() as session:
        nppa_1, cghs_1 = await seed_tariff_tables(session)
        nppa_2, cghs_2 = await seed_tariff_tables(session)
        assert nppa_1 >= 250 and cghs_1 >= 1500
        assert nppa_2 == 0 and cghs_2 == 0

        index = await TariffIndex.load_from_db(session)
    await dm.dispose()

    bms = next(r for r in index.nppa_records if r.item_code == "NPPA-STENT-BMS")
    des = next(r for r in index.nppa_records if r.item_code == "NPPA-STENT-DES")
    assert bms.ceiling_price_inr == Decimal("10762.15")
    assert des.ceiling_price_inr == Decimal("39186.03")

    chole = next(r for r in index.cghs_records if r.cghs_code == "CGHS-SURG-LAP-CHOLE")
    # Tier Y (0.90) * Non-NABH (0.85) * General Ward (0.95) on 26500.00 = 19258.88
    adjusted = chole.adjusted_reference_rate(
        FacilityContext(city_tier="Y", is_nabh=False, ward_category="general")
    )
    assert adjusted == Decimal("19258.88")
