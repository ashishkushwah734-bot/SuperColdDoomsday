import asyncio
from datetime import UTC, datetime, timedelta
from typing import Protocol

import aioboto3
from backend.app.core.config import Settings, get_settings
from backend.app.core.crypto import AES256GCMCipher
from botocore.config import Config as BotoConfig
from botocore.exceptions import ClientError


class ObjectStorageBackend(Protocol):
    async def ensure_bucket(self) -> None: ...
    async def verify_connectivity(self) -> bool: ...
    async def put_encrypted(self, object_key: str, plaintext: bytes, aad: str) -> None: ...
    async def get_decrypted(self, object_key: str, aad: str) -> bytes | None: ...
    async def put_proof_crop(self, object_key: str, jpeg_bytes: bytes) -> None: ...
    async def generate_presigned_get_url(
        self, object_key: str, expires_seconds: int = 120
    ) -> str | None: ...
    async def ensure_24h_lifecycle_rule(self) -> bool: ...
    async def delete_object(self, object_key: str) -> None: ...
    async def delete_prefix(self, prefix: str) -> int: ...


class S3EncryptedStorage:
    def __init__(
        self, settings: Settings | None = None, cipher: AES256GCMCipher | None = None
    ) -> None:
        self.settings = settings or get_settings()
        self.cipher = cipher or AES256GCMCipher.from_settings(self.settings)
        self._session = aioboto3.Session(
            aws_access_key_id=self.settings.s3_access_key,
            aws_secret_access_key=self.settings.s3_secret_key.get_secret_value(),
            region_name=self.settings.s3_region,
        )
        self._boto_config = BotoConfig(
            signature_version="s3v4",
            retries={"max_attempts": 3, "mode": "standard"},
            connect_timeout=5,
            read_timeout=15,
        )

    def _client_kwargs(self) -> dict[str, object]:
        kwargs: dict[str, object] = {
            "region_name": self.settings.s3_region,
            "config": self._boto_config,
        }
        if self.settings.s3_endpoint_url:
            kwargs["endpoint_url"] = self.settings.s3_endpoint_url
        return kwargs

    async def ensure_bucket(self) -> None:
        async with self._session.client("s3", **self._client_kwargs()) as s3:
            try:
                await s3.head_bucket(Bucket=self.settings.s3_bucket)
            except ClientError:
                await s3.create_bucket(Bucket=self.settings.s3_bucket)

    async def verify_connectivity(self) -> bool:
        try:
            async with self._session.client("s3", **self._client_kwargs()) as s3:
                await s3.head_bucket(Bucket=self.settings.s3_bucket)
            return True
        except Exception:
            return False

    async def put_encrypted(self, object_key: str, plaintext: bytes, aad: str) -> None:
        encrypted = self.cipher.encrypt(plaintext, aad.encode("utf-8"))
        expires_at = (
            datetime.now(UTC) + timedelta(hours=self.settings.artifact_ttl_hours)
        ).isoformat()
        async with self._session.client("s3", **self._client_kwargs()) as s3:
            await s3.put_object(
                Bucket=self.settings.s3_bucket,
                Key=object_key,
                Body=encrypted,
                ContentType="application/octet-stream",
                Metadata={"ttl-expires-at": expires_at},
            )

    async def get_decrypted(self, object_key: str, aad: str) -> bytes | None:
        async with self._session.client("s3", **self._client_kwargs()) as s3:
            try:
                resp = await s3.get_object(Bucket=self.settings.s3_bucket, Key=object_key)
                encrypted = await resp["Body"].read()
            except ClientError:
                return None
        return self.cipher.decrypt(encrypted, aad.encode("utf-8"))

    async def put_proof_crop(self, object_key: str, jpeg_bytes: bytes) -> None:
        expires_at = (
            datetime.now(UTC) + timedelta(hours=self.settings.artifact_ttl_hours)
        ).isoformat()
        async with self._session.client("s3", **self._client_kwargs()) as s3:
            await s3.put_object(
                Bucket=self.settings.s3_bucket,
                Key=object_key,
                Body=jpeg_bytes,
                ContentType="image/jpeg",
                CacheControl="private, max-age=120",
                Metadata={"ttl-expires-at": expires_at},
            )

    async def generate_presigned_get_url(
        self, object_key: str, expires_seconds: int = 120
    ) -> str | None:
        async with self._session.client("s3", **self._client_kwargs()) as s3:
            url = await s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.settings.s3_bucket, "Key": object_key},
                ExpiresIn=expires_seconds,
            )
            return str(url)

    async def ensure_24h_lifecycle_rule(self) -> bool:
        ttl_days = max(1, (self.settings.artifact_ttl_hours + 23) // 24)
        rule_config = {
            "Rules": [
                {
                    "ID": "medrecon-auto-purge-24h",
                    "Filter": {"Prefix": "jobs/"},
                    "Status": "Enabled",
                    "Expiration": {"Days": ttl_days},
                }
            ]
        }
        async with self._session.client("s3", **self._client_kwargs()) as s3:
            try:
                await s3.put_bucket_lifecycle_configuration(
                    Bucket=self.settings.s3_bucket,
                    LifecycleConfiguration=rule_config,
                )
                return True
            except ClientError:
                return False

    async def delete_object(self, object_key: str) -> None:
        async with self._session.client("s3", **self._client_kwargs()) as s3:
            await s3.delete_object(Bucket=self.settings.s3_bucket, Key=object_key)

    async def delete_prefix(self, prefix: str) -> int:
        deleted = 0
        async with self._session.client("s3", **self._client_kwargs()) as s3:
            paginator = s3.get_paginator("list_objects_v2")
            async for page in paginator.paginate(Bucket=self.settings.s3_bucket, Prefix=prefix):
                contents = page.get("Contents", [])
                if not contents:
                    continue
                objects = [{"Key": item["Key"]} for item in contents]
                await s3.delete_objects(Bucket=self.settings.s3_bucket, Delete={"Objects": objects})
                deleted += len(objects)
        return deleted


class LocalMemoryObjectStore:
    """In-memory AES-256-GCM object store mirroring S3EncryptedStorage for tests and local runs."""

    def __init__(
        self, settings: Settings | None = None, cipher: AES256GCMCipher | None = None
    ) -> None:
        self.settings = settings or get_settings()
        self.cipher = cipher or AES256GCMCipher.from_settings(self.settings)
        self._objects: dict[str, tuple[bytes, datetime]] = {}
        self._lock = asyncio.Lock()

    async def ensure_bucket(self) -> None:
        return None

    async def verify_connectivity(self) -> bool:
        return True

    async def put_encrypted(self, object_key: str, plaintext: bytes, aad: str) -> None:
        encrypted = self.cipher.encrypt(plaintext, aad.encode("utf-8"))
        expires_at = datetime.now(UTC) + timedelta(hours=self.settings.artifact_ttl_hours)
        async with self._lock:
            self._objects[object_key] = (encrypted, expires_at)

    async def get_decrypted(self, object_key: str, aad: str) -> bytes | None:
        async with self._lock:
            item = self._objects.get(object_key)
            if item is None:
                return None
            encrypted, expires_at = item
            if datetime.now(UTC) >= expires_at:
                self._objects.pop(object_key, None)
                return None
        return self.cipher.decrypt(encrypted, aad.encode("utf-8"))

    async def put_proof_crop(self, object_key: str, jpeg_bytes: bytes) -> None:
        await self.put_encrypted(object_key, jpeg_bytes, aad="proof")

    async def generate_presigned_get_url(
        self, object_key: str, expires_seconds: int = 120
    ) -> str | None:
        _ = (object_key, expires_seconds)
        return None

    async def ensure_24h_lifecycle_rule(self) -> bool:
        return True

    async def delete_object(self, object_key: str) -> None:
        async with self._lock:
            self._objects.pop(object_key, None)

    async def delete_prefix(self, prefix: str) -> int:
        async with self._lock:
            keys = [k for k in self._objects if k.startswith(prefix)]
            for key in keys:
                self._objects.pop(key, None)
            return len(keys)
