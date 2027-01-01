import asyncio

from backend.app.core.config import get_settings
from backend.app.db.seed_tariffs import seed_tariff_tables
from backend.app.db.session import DatabaseManager


async def main() -> None:
    settings = get_settings()
    db_manager = DatabaseManager(settings)
    try:
        async with db_manager.session_factory() as session:
            nppa_added, cghs_added = await seed_tariff_tables(session)
            print(
                f"Tariff seed complete: nppa_added={nppa_added}, cghs_added={cghs_added}"
            )
    finally:
        await db_manager.dispose()


if __name__ == "__main__":
    asyncio.run(main())
