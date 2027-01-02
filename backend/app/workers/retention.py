import asyncio
import json
import logging
from datetime import UTC, datetime, timedelta

from backend.app.core.storage import ObjectStorageBackend
from backend.app.db.models import AuditJob, AuditPage
from backend.app.db.session import DatabaseManager
from sqlalchemy import delete, or_, select

logger = logging.getLogger("medrecon.retention")


async def purge_expired_artifacts_once(
    db_manager: DatabaseManager,
    storage: ObjectStorageBackend,
    artifact_ttl_hours: int = 24,
) -> tuple[int, int]:
    """Hard-deletes expired DB jobs and orphaned storage artifacts without logging PII."""
    now = datetime.now(UTC)
    ttl_cutoff = now - timedelta(hours=max(1, artifact_ttl_hours))
    purged_jobs = 0

    async with db_manager.session_factory() as session:
        expired_jobs = (
            await session.scalars(
                select(AuditJob).where(
                    AuditJob.purged_at.is_(None),
                    or_(AuditJob.expires_at <= now, AuditJob.created_at <= ttl_cutoff),
                )
            )
        ).all()
        for job in expired_jobs:
            await storage.delete_prefix(f"jobs/{job.id}/")
            await session.execute(delete(AuditPage).where(AuditPage.job_id == job.id))
            job.status = "purged"
            job.purged_at = now
            job.report_payload = None
            purged_jobs += 1
        await session.commit()

    purged_objects = await storage.purge_expired_objects(ttl_cutoff)
    logger.info(
        json.dumps(
            {
                "event": "artifact_purge_completed",
                "purged_jobs": purged_jobs,
                "purged_objects": purged_objects,
            },
            separators=(",", ":"),
        )
    )
    return purged_jobs, purged_objects


async def hourly_retention_loop(
    db_manager: DatabaseManager,
    storage: ObjectStorageBackend,
    artifact_ttl_hours: int = 24,
    interval_seconds: int = 3600,
) -> None:
    """Runs periodic artifact expiration cleanup in single-node deployments."""
    while True:
        try:
            await purge_expired_artifacts_once(
                db_manager=db_manager,
                storage=storage,
                artifact_ttl_hours=artifact_ttl_hours,
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning(
                json.dumps(
                    {"event": "artifact_purge_failed", "error_type": type(exc).__name__},
                    separators=(",", ":"),
                )
            )
        await asyncio.sleep(max(60, interval_seconds))
