from datetime import datetime, timedelta, timezone

from backend.app.core.ephemeral_store import EphemeralAuditStore, EphemeralProgressEvent


async def test_ephemeral_ttl_expiration_and_pubsub():
    store = EphemeralAuditStore(ttl_seconds=10)
    rec = await store.create_session("sess-1", {"ok": True})
    assert await store.get_session("sess-1") is not None

    rec.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert await store.get_session("sess-1") is None
    assert await store.active_count() == 0

    await store.create_session("sess-2")
    assert await store.delete_session("sess-2")
    assert not await store.delete_session("sess-2")

    await store.publish_progress(
        EphemeralProgressEvent(
            job_id="j1",
            status="processing",
            stage_label="Cleaning up scan...",
            progress_pct=25,
            processed_pages=1,
            total_pages=4,
        )
    )
