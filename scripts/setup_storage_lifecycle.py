import asyncio
import sys

from backend.app.core.config import get_settings
from backend.app.core.storage import S3EncryptedStorage


async def main() -> int:
    settings = get_settings()
    if settings.storage_backend != "s3":
        print("STORAGE_BACKEND is not s3; skipping bucket lifecycle configuration.")
        return 0
    storage = S3EncryptedStorage(settings)
    await storage.ensure_bucket()
    applied = await storage.ensure_24h_lifecycle_rule()
    print(f"Bucket={settings.s3_bucket} 24h lifecycle rule applied={applied}")
    return 0 if applied else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
