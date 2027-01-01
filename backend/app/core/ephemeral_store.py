import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import json


@dataclass
class EphemeralProgressEvent:
    job_id: str
    status: str
    stage_label: str
    progress_pct: int
    processed_pages: int
    total_pages: int


@dataclass
class EphemeralSessionRecord:
    session_id: str
    created_at: datetime
    expires_at: datetime
    payload: dict = field(default_factory=dict)


class EphemeralAuditStore:
    """In-memory TTL store and async pub/sub hub used for SSE progress and DPDP purge tests."""

    def __init__(self, ttl_seconds: int = 900) -> None:
        self._ttl_seconds = ttl_seconds
        self._sessions: dict[str, EphemeralSessionRecord] = {}
        self._subscribers: dict[str, list[asyncio.Queue[str]]] = {}
        self._lock = asyncio.Lock()

    async def create_session(self, session_id: str, payload: dict | None = None) -> EphemeralSessionRecord:
        now = datetime.now(timezone.utc)
        rec = EphemeralSessionRecord(
            session_id=session_id,
            created_at=now,
            expires_at=now + timedelta(seconds=self._ttl_seconds),
            payload=dict(payload or {}),
        )
        async with self._lock:
            self._sessions[session_id] = rec
        return rec

    async def get_session(self, session_id: str) -> EphemeralSessionRecord | None:
        async with self._lock:
            rec = self._sessions.get(session_id)
            if rec is None:
                return None
            if datetime.now(timezone.utc) >= rec.expires_at:
                self._sessions.pop(session_id, None)
                return None
            return rec

    async def delete_session(self, session_id: str) -> bool:
        async with self._lock:
            existed = self._sessions.pop(session_id, None) is not None
            self._subscribers.pop(session_id, None)
            return existed

    async def purge_expired(self) -> int:
        now = datetime.now(timezone.utc)
        async with self._lock:
            expired = [sid for sid, rec in self._sessions.items() if now >= rec.expires_at]
            for sid in expired:
                self._sessions.pop(sid, None)
                self._subscribers.pop(sid, None)
            return len(expired)

    async def active_count(self) -> int:
        await self.purge_expired()
        async with self._lock:
            return len(self._sessions)

    async def publish_progress(self, event: EphemeralProgressEvent) -> None:
        encoded = json.dumps(
            {
                "job_id": event.job_id,
                "status": event.status,
                "stage_label": event.stage_label,
                "progress_pct": event.progress_pct,
                "processed_pages": event.processed_pages,
                "total_pages": event.total_pages,
            }
        )
        async with self._lock:
            queues = list(self._subscribers.get(event.job_id, []))
        for queue in queues:
            await queue.put(encoded)

    async def subscribe_progress(self, job_id: str) -> AsyncIterator[str]:
        queue: asyncio.Queue[str] = asyncio.Queue()
        async with self._lock:
            self._subscribers.setdefault(job_id, []).append(queue)
        try:
            while True:
                msg = await queue.get()
                yield msg
        finally:
            async with self._lock:
                listeners = self._subscribers.get(job_id, [])
                if queue in listeners:
                    listeners.remove(queue)
