import asyncio
from datetime import UTC, datetime, timedelta
from typing import Protocol

import aioboto3
import httpx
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
    async def purge_expired_objects(self, cutoff: datetime) -> int: ...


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
        boto_kwargs: dict[str, object] = {
            "signature_version": "s3v4",
            "retries": {"max_attempts": 3, "mode": "standard"},
            "connect_timeout": 5,
            "read_timeout": 15,
        }
        if self.settings.s3_endpoint_url:
            # Supabase Storage S3 and MinIO require path-style addressing over custom endpoints.
            boto_kwargs["s3"] = {"addressing_style": "path"}
        self._boto_config = BotoConfig(**boto_kwargs)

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
                try:
                    await s3.head_bucket(Bucket=self.settings.s3_bucket)
                except ClientError:
                    await s3.list_objects_v2(
                        Bucket=self.settings.s3_bucket, Prefix="jobs/", MaxKeys=1
                    )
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

    async def purge_expired_objects(self, cutoff: datetime) -> int:
        deleted = 0
        async with self._session.client("s3", **self._client_kwargs()) as s3:
            paginator = s3.get_paginator("list_objects_v2")
            async for page in paginator.paginate(Bucket=self.settings.s3_bucket, Prefix="jobs/"):
                stale: list[dict[str, str]] = []
                for item in page.get("Contents", []):
                    last_modified = item.get("LastModified")
                    if isinstance(last_modified, datetime):
                        lm_utc = (
                            last_modified
                            if last_modified.tzinfo
                            else last_modified.replace(tzinfo=UTC)
                        )
                        if lm_utc <= cutoff:
                            stale.append({"Key": item["Key"]})
                if stale:
                    await s3.delete_objects(
                        Bucket=self.settings.s3_bucket, Delete={"Objects": stale}
                    )
                    deleted += len(stale)
        return deleted


class SupabaseStorageBackend:
    """Supabase Storage REST adapter for free-tier projects without separate S3 keys."""

    def __init__(
        self,
        settings: Settings | None = None,
        cipher: AES256GCMCipher | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.cipher = cipher or AES256GCMCipher.from_settings(self.settings)
        self._base_url = self.settings.supabase_url.rstrip("/")
        self._service_key = self.settings.supabase_service_key.get_secret_value().strip()
        self._bucket = self.settings.s3_bucket
        self._transport = transport

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {
            "apikey": self._service_key,
            "User-Agent": "medrecon-backend/1.0",
        }
        if not self._service_key.startswith("sb_secret_"):
            headers["Authorization"] = f"Bearer {self._service_key}"
        if extra:
            headers.update(extra)
        return headers

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self._base_url,
            headers=self._headers(),
            timeout=httpx.Timeout(15.0, connect=5.0),
            transport=self._transport,
        )

    async def ensure_bucket(self) -> None:
        async with self._client() as client:
            check = await client.get(f"/storage/v1/bucket/{self._bucket}")
            if check.status_code == 200:
                return
            await client.post(
                "/storage/v1/bucket",
                json={"id": self._bucket, "name": self._bucket, "public": False},
            )

    async def verify_connectivity(self) -> bool:
        try:
            async with self._client() as client:
                resp = await client.get(f"/storage/v1/bucket/{self._bucket}")
                return resp.status_code == 200
        except Exception:
            return False

    async def _upload_bytes(self, object_key: str, payload: bytes, content_type: str) -> None:
        async with self._client() as client:
            resp = await client.post(
                f"/storage/v1/object/{self._bucket}/{object_key.lstrip('/')}",
                content=payload,
                headers={"x-upsert": "true", "Content-Type": content_type},
            )
            resp.raise_for_status()

    async def put_encrypted(self, object_key: str, plaintext: bytes, aad: str) -> None:
        encrypted = self.cipher.encrypt(plaintext, aad.encode("utf-8"))
        await self._upload_bytes(object_key, encrypted, "application/octet-stream")

    async def get_decrypted(self, object_key: str, aad: str) -> bytes | None:
        async with self._client() as client:
            resp = await client.get(f"/storage/v1/object/{self._bucket}/{object_key.lstrip('/')}")
            if resp.status_code in {400, 404}:
                return None
            resp.raise_for_status()
            encrypted = resp.content
        return self.cipher.decrypt(encrypted, aad.encode("utf-8"))

    async def put_proof_crop(self, object_key: str, jpeg_bytes: bytes) -> None:
        await self._upload_bytes(object_key, jpeg_bytes, "image/jpeg")

    async def generate_presigned_get_url(
        self, object_key: str, expires_seconds: int = 120
    ) -> str | None:
        async with self._client() as client:
            resp = await client.post(
                f"/storage/v1/object/sign/{self._bucket}/{object_key.lstrip('/')}",
                json={"expiresIn": expires_seconds},
            )
            if resp.status_code >= 400:
                return None
            data = resp.json()
            signed = str(data.get("signedURL") or data.get("signedUrl") or "")
            if not signed:
                return None
            if signed.startswith("https://"):
                return signed
            if signed.startswith("/storage/v1"):
                return f"{self._base_url}{signed}"
            if not signed.startswith("/"):
                signed = "/" + signed
            return f"{self._base_url}/storage/v1{signed}"

    async def ensure_24h_lifecycle_rule(self) -> bool:
        # Free Supabase Storage uses periodic worker cleanup rather than AWS XML lifecycle rules.
        return False

    async def _list_recursive(
        self, client: httpx.AsyncClient, prefix: str
    ) -> list[tuple[str, datetime | None]]:
        clean_prefix = prefix.strip("/")
        results: list[tuple[str, datetime | None]] = []
        offset = 0
        while True:
            resp = await client.post(
                f"/storage/v1/object/list/{self._bucket}",
                json={"prefix": clean_prefix, "limit": 100, "offset": offset},
            )
            if resp.status_code >= 400:
                break
            entries = resp.json()
            if not entries:
                break
            for entry in entries:
                name = str(entry.get("name") or "")
                if not name:
                    continue
                full_key = f"{clean_prefix}/{name}" if clean_prefix else name
                if entry.get("id") is None:
                    results.extend(await self._list_recursive(client, full_key))
                else:
                    created_raw = entry.get("created_at") or entry.get("updated_at")
                    created_dt: datetime | None = None
                    if isinstance(created_raw, str):
                        try:
                            created_dt = datetime.fromisoformat(
                                created_raw.replace("Z", "+00:00")
                            )
                        except ValueError:
                            created_dt = None
                    results.append((full_key, created_dt))
            if len(entries) < 100:
                break
            offset += 100
        return results

    async def _delete_keys(self, client: httpx.AsyncClient, keys: list[str]) -> int:
        deleted = 0
        for idx in range(0, len(keys), 100):
            batch = keys[idx : idx + 100]
            resp = await client.request(
                "DELETE",
                f"/storage/v1/object/{self._bucket}",
                json={"prefixes": batch},
            )
            if resp.status_code < 400:
                deleted += len(batch)
        return deleted

    async def delete_object(self, object_key: str) -> None:
        async with self._client() as client:
            await self._delete_keys(client, [object_key.lstrip("/")])

    async def delete_prefix(self, prefix: str) -> int:
        async with self._client() as client:
            items = await self._list_recursive(client, prefix)
            if not items:
                return 0
            return await self._delete_keys(client, [key for key, _ in items])

    async def purge_expired_objects(self, cutoff: datetime) -> int:
        async with self._client() as client:
            items = await self._list_recursive(client, "jobs")
            expired_keys = [
                key
                for key, created_dt in items
                if created_dt is not None
                and (created_dt if created_dt.tzinfo else created_dt.replace(tzinfo=UTC)) <= cutoff
            ]
            if not expired_keys:
                return 0
            return await self._delete_keys(client, expired_keys)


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

    async def purge_expired_objects(self, cutoff: datetime) -> int:
        now = datetime.now(UTC)
        async with self._lock:
            ttl_delta = timedelta(hours=self.settings.artifact_ttl_hours)
            keys = [
                k
                for k, (_, expires_at) in self._objects.items()
                if expires_at <= now or (expires_at - ttl_delta) <= cutoff
            ]
            for key in keys:
                self._objects.pop(key, None)
            return len(keys)


def build_storage_backend(settings: Settings | None = None) -> ObjectStorageBackend:
    cfg = settings or get_settings()
    if cfg.storage_backend == "s3":
        return S3EncryptedStorage(cfg)
    if cfg.storage_backend == "supabase":
        return SupabaseStorageBackend(cfg)
    return LocalMemoryObjectStore(cfg)
