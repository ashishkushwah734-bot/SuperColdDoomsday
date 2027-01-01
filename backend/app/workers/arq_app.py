import logging
import uuid
from datetime import UTC, datetime

import redis.asyncio as aioredis
from arq import create_pool, cron
from arq.connections import RedisSettings
from backend.app.core.config import get_settings
from backend.app.core.metrics import QUEUE_DEPTH
from backend.app.core.storage import LocalMemoryObjectStore, S3EncryptedStorage
from backend.app.db.models import AuditJob
from backend.app.db.session import DatabaseManager
from backend.app.db.tariff_store import TariffIndex
from backend.app.schemas.extraction import ExtractedPacket
from backend.app.workers.pipeline import (
    QUEUE_AI_EXTRACT,
    QUEUE_CV_PREPROCESS,
    QUEUE_RECONCILE,
    ArqQueueBroker,
    execute_ai_stage,
    execute_cv_stage,
    execute_reconcile_stage,
    mark_job_failed,
)
from sqlalchemy import select

logger = logging.getLogger("medrecon.arq")


def _redis_settings() -> RedisSettings:
    dsn = get_settings().redis_url or "redis://localhost:6379/0"
    cfg = RedisSettings.from_dsn(dsn)
    cfg.conn_timeout = 10
    cfg.conn_retries = 5
    return cfg


async def startup(ctx: dict) -> None:
    settings = get_settings()
    db_manager = DatabaseManager(settings)
    storage = (
        S3EncryptedStorage(settings)
        if settings.storage_backend == "s3"
        else LocalMemoryObjectStore(settings)
    )
    redis_client = aioredis.from_url(
        settings.redis_url,
        decode_responses=False,
        socket_keepalive=True,
        health_check_interval=30,
        retry_on_timeout=True,
    )
    arq_pool = await create_pool(_redis_settings())
    async with db_manager.session_factory() as session:
        tariff_index = await TariffIndex.load_from_db(session)
    ctx["settings"] = settings
    ctx["db"] = db_manager
    ctx["storage"] = storage
    ctx["broker"] = ArqQueueBroker(redis_client=redis_client, arq_pool=arq_pool)
    ctx["tariff_index"] = tariff_index


async def shutdown(ctx: dict) -> None:
    if "broker" in ctx:
        await ctx["broker"].close()
    if "db" in ctx:
        await ctx["db"].dispose()


async def task_cv_preprocess(ctx: dict, job_id_str: str) -> None:
    job_id = uuid.UUID(job_id_str)
    broker: ArqQueueBroker = ctx["broker"]
    QUEUE_DEPTH.labels(queue=QUEUE_CV_PREPROCESS).dec()
    try:
        await execute_cv_stage(job_id, ctx["settings"], ctx["db"], ctx["storage"], broker)
        await broker.enqueue_ai(job_id)
    except Exception as exc:
        logger.exception("CV stage error for %s", job_id_str)
        await broker.push_dlq(job_id, QUEUE_CV_PREPROCESS, str(exc))
        await mark_job_failed(
            ctx["db"],
            broker,
            job_id,
            QUEUE_CV_PREPROCESS,
            "Page preprocessing failed. Please upload clearer photos.",
        )


async def task_ai_extract(ctx: dict, job_id_str: str) -> None:
    job_id = uuid.UUID(job_id_str)
    broker: ArqQueueBroker = ctx["broker"]
    QUEUE_DEPTH.labels(queue=QUEUE_AI_EXTRACT).dec()
    try:
        packet = await execute_ai_stage(job_id, ctx["settings"], ctx["db"], ctx["storage"], broker)
        await broker.enqueue_reconcile(job_id, packet.model_dump_json())
    except Exception as exc:
        logger.exception("AI extract stage error for %s", job_id_str)
        await broker.push_dlq(job_id, QUEUE_AI_EXTRACT, str(exc))
        await mark_job_failed(
            ctx["db"],
            broker,
            job_id,
            QUEUE_AI_EXTRACT,
            "We could not read the uploaded scan cleanly. Please try again in a moment.",
        )


async def task_reconcile(ctx: dict, job_id_str: str, packet_json: str) -> None:
    job_id = uuid.UUID(job_id_str)
    broker: ArqQueueBroker = ctx["broker"]
    QUEUE_DEPTH.labels(queue=QUEUE_RECONCILE).dec()
    try:
        packet = ExtractedPacket.model_validate_json(packet_json)
        await execute_reconcile_stage(
            job_id,
            ctx["settings"],
            ctx["db"],
            ctx["tariff_index"],
            broker,
            packet,
        )
    except Exception as exc:
        logger.exception("Reconcile stage error for %s", job_id_str)
        await broker.push_dlq(job_id, QUEUE_RECONCILE, str(exc))
        await mark_job_failed(
            ctx["db"],
            broker,
            job_id,
            QUEUE_RECONCILE,
            "Audit verification encountered an unexpected error.",
        )


async def purge_expired_artifacts_cron(ctx: dict) -> int:
    db_manager: DatabaseManager = ctx["db"]
    storage = ctx["storage"]
    now = datetime.now(UTC)
    purged = 0
    async with db_manager.session_factory() as session:
        expired_jobs = (
            await session.scalars(
                select(AuditJob).where(AuditJob.expires_at <= now, AuditJob.purged_at.is_(None))
            )
        ).all()
        for job in expired_jobs:
            await storage.delete_prefix(f"jobs/{job.id}/")
            job.status = "purged"
            job.purged_at = now
            job.report_payload = None
            purged += 1
        await session.commit()
    return purged


class CVWorkerSettings:
    queue_name = QUEUE_CV_PREPROCESS
    functions = [task_cv_preprocess]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = _redis_settings()
    max_jobs = 8
    job_timeout = 120


class AIWorkerSettings:
    queue_name = QUEUE_AI_EXTRACT
    functions = [task_ai_extract]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = _redis_settings()
    max_jobs = 16
    job_timeout = 180


class ReconcileWorkerSettings:
    queue_name = QUEUE_RECONCILE
    functions = [task_reconcile]
    cron_jobs = [cron(purge_expired_artifacts_cron, minute={0, 15, 30, 45})]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = _redis_settings()
    max_jobs = 24
    job_timeout = 90
