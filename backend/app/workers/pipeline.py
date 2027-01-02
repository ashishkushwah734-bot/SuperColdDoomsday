import asyncio
import gc
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from decimal import Decimal
from typing import Protocol

from backend.app.ai import build_extraction_provider, classify_pages
from backend.app.core.config import Settings, get_settings
from backend.app.core.ephemeral_store import EphemeralAuditStore, EphemeralProgressEvent
from backend.app.core.metrics import DLQ_JOBS_TOTAL, PIPELINE_STAGE_LATENCY_SECONDS, QUEUE_DEPTH
from backend.app.core.storage import ObjectStorageBackend
from backend.app.cv import mask_header_pii, preprocess_page_bytes
from backend.app.db.models import (
    AuditEventLog,
    AuditFindingRecord,
    AuditJob,
    AuditPage,
    ExtractedLineItem,
)
from backend.app.db.session import DatabaseManager
from backend.app.db.tariff_store import TariffIndex
from backend.app.engine import reconcile_packet
from backend.app.schemas.audit import FacilityContext, PageProgressItem
from backend.app.schemas.extraction import DocRole, ExtractedPacket
from sqlalchemy import delete, select

logger = logging.getLogger("medrecon.worker")

QUEUE_CV_PREPROCESS = "queue:cv_preprocess"
QUEUE_AI_EXTRACT = "queue:ai_extract"
QUEUE_RECONCILE = "queue:reconcile"
QUEUE_DLQ = "queue:dlq"


class QueueBroker(Protocol):
    async def enqueue_audit(self, job_id: uuid.UUID) -> None: ...
    async def publish_event(self, event: EphemeralProgressEvent) -> None: ...
    def subscribe_events(self, job_id: str) -> AsyncIterator[str]: ...
    async def close(self) -> None: ...


async def _update_job_progress(
    db_manager: DatabaseManager,
    broker: QueueBroker,
    job_id: uuid.UUID,
    status: str,
    stage_label: str,
    progress_pct: int,
    processed_pages: int,
    total_pages: int,
) -> None:
    async with db_manager.session_factory() as session:
        job = await session.scalar(select(AuditJob).where(AuditJob.id == job_id))
        if job is not None:
            job.status = status
            job.stage_label = stage_label
            job.progress_pct = progress_pct
            job.processed_pages = processed_pages
            await session.commit()
    await broker.publish_event(
        EphemeralProgressEvent(
            job_id=str(job_id),
            status=status,
            stage_label=stage_label,
            progress_pct=progress_pct,
            processed_pages=processed_pages,
            total_pages=total_pages,
        )
    )


async def execute_cv_stage(
    job_id: uuid.UUID,
    settings: Settings,
    db_manager: DatabaseManager,
    storage: ObjectStorageBackend,
    broker: QueueBroker,
) -> list[tuple[int, DocRole, bytes, bool]]:
    started = time.perf_counter()
    async with db_manager.session_factory() as session:
        pages = list(
            (
                await session.scalars(
                    select(AuditPage)
                    .where(AuditPage.job_id == job_id)
                    .order_by(AuditPage.page_index)
                )
            ).all()
        )

    total_pages = len(pages)
    await _update_job_progress(
        db_manager,
        broker,
        job_id,
        status="preprocessing",
        stage_label="Cleaning up scan...",
        progress_pct=15,
        processed_pages=0,
        total_pages=total_pages,
    )

    prepared: list[tuple[int, DocRole, bytes, bool]] = []
    for idx, page in enumerate(pages):
        raw_bytes = await storage.get_decrypted(page.raw_object_key, aad=str(job_id))
        if raw_bytes is None:
            raise FileNotFoundError(f"Missing raw artifact for page {page.page_index}")

        if page.raw_object_key.endswith(".pdf"):
            cleaned_key = f"jobs/{job_id}/cleaned/page_{page.page_index}.pdf"
            await storage.put_encrypted(cleaned_key, raw_bytes, aad=str(job_id))
            prepared.append((page.page_index, page.doc_role, raw_bytes, True))  # type: ignore[arg-type]
            blur_score, glare_ratio, quality_ok, width_px, height_px = 120.0, 0.0, True, 0, 0
            del raw_bytes
        else:
            cv_res = await asyncio.to_thread(
                preprocess_page_bytes,
                raw_bytes,
                page.page_index,
                settings.min_ocr_blur_laplacian_score,
            )
            del raw_bytes
            masked_bytes, _ = await asyncio.to_thread(
                mask_header_pii,
                cv_res.cleaned_bytes,
                settings.enable_header_pii_masking,
            )
            cleaned_key = f"jobs/{job_id}/cleaned/page_{page.page_index}.jpg"
            await storage.put_encrypted(cleaned_key, masked_bytes, aad=str(job_id))
            prepared.append((page.page_index, page.doc_role, masked_bytes, cv_res.quality_ok))  # type: ignore[arg-type]
            blur_score = cv_res.blur_score
            glare_ratio = cv_res.glare_ratio
            quality_ok = cv_res.quality_ok
            width_px = cv_res.width_px
            height_px = cv_res.height_px
            del cv_res, masked_bytes

        async with db_manager.session_factory() as session:
            db_page = await session.scalar(select(AuditPage).where(AuditPage.id == page.id))
            if db_page is not None:
                db_page.cleaned_object_key = cleaned_key
                db_page.blur_score = blur_score
                db_page.glare_ratio = glare_ratio
                db_page.quality_ok = quality_ok
                db_page.width_px = width_px
                db_page.height_px = height_px
                db_page.status = "preprocessed"
                await session.commit()

        pct = 15 + int(((idx + 1) / max(1, total_pages)) * 25)
        await _update_job_progress(
            db_manager,
            broker,
            job_id,
            status="preprocessing",
            stage_label="Cleaning up scan...",
            progress_pct=pct,
            processed_pages=idx + 1,
            total_pages=total_pages,
        )

    gc.collect()
    PIPELINE_STAGE_LATENCY_SECONDS.labels(stage="cv_preprocess").observe(
        time.perf_counter() - started
    )
    return prepared


async def execute_ai_stage(
    job_id: uuid.UUID,
    settings: Settings,
    db_manager: DatabaseManager,
    storage: ObjectStorageBackend,
    broker: QueueBroker,
    prepared: list[tuple[int, DocRole, bytes, bool]] | None = None,
) -> ExtractedPacket:
    started = time.perf_counter()
    if prepared is None:
        async with db_manager.session_factory() as session:
            pages = list(
                (
                    await session.scalars(
                        select(AuditPage)
                        .where(AuditPage.job_id == job_id)
                        .order_by(AuditPage.page_index)
                    )
                ).all()
            )
        prepared = []
        for page in pages:
            key = page.cleaned_object_key or page.raw_object_key
            data = await storage.get_decrypted(key, aad=str(job_id))
            if data is None:
                raise FileNotFoundError(f"Missing cleaned artifact for page {page.page_index}")
            prepared.append((page.page_index, page.doc_role, data, page.quality_ok))  # type: ignore[arg-type]

    total_pages = len(prepared)
    await _update_job_progress(
        db_manager,
        broker,
        job_id,
        status="extracting",
        stage_label="Reading line items...",
        progress_pct=45,
        processed_pages=0,
        total_pages=total_pages,
    )

    classifications = await classify_pages(
        page_count=total_pages,
        role_hints=[role for _, role, _, _ in prepared],
        quality_flags=[q for _, _, _, q in prepared],
    )
    provider = build_extraction_provider(settings)
    packet = await provider.extract_packet(
        pages=[(idx, role, data) for idx, role, data, _ in prepared],
        classifications=classifications,
    )

    async with db_manager.session_factory() as session:
        await session.execute(delete(ExtractedLineItem).where(ExtractedLineItem.job_id == job_id))
        for item in packet.line_items:
            session.add(
                ExtractedLineItem(
                    job_id=job_id,
                    page_index=item.page_index,
                    line_index=item.line_index,
                    raw_description=item.raw_description,
                    service_date=item.service_date,
                    category=item.category,
                    qty_raw=item.qty_raw,
                    unit_rate_raw=item.unit_rate_raw,
                    tax_raw=item.tax_raw,
                    line_total_raw=item.line_total_raw,
                    bbox=item.bbox.as_list(),
                    confidence=item.confidence,
                )
            )
        await session.commit()

    await _update_job_progress(
        db_manager,
        broker,
        job_id,
        status="extracting",
        stage_label="Reading line items...",
        progress_pct=75,
        processed_pages=total_pages,
        total_pages=total_pages,
    )
    PIPELINE_STAGE_LATENCY_SECONDS.labels(stage="ai_extract").observe(time.perf_counter() - started)
    return packet


async def execute_reconcile_stage(
    job_id: uuid.UUID,
    settings: Settings,
    db_manager: DatabaseManager,
    tariff_index: TariffIndex,
    broker: QueueBroker,
    packet: ExtractedPacket,
) -> None:
    started = time.perf_counter()
    async with db_manager.session_factory() as session:
        job = await session.scalar(select(AuditJob).where(AuditJob.id == job_id))
        if job is None:
            return
        pages = list(
            (
                await session.scalars(
                    select(AuditPage)
                    .where(AuditPage.job_id == job_id)
                    .order_by(AuditPage.page_index)
                )
            ).all()
        )
        total_pages = len(pages)

    await _update_job_progress(
        db_manager,
        broker,
        job_id,
        status="reconciling",
        stage_label="Checking totals & govt price caps...",
        progress_pct=85,
        processed_pages=total_pages,
        total_pages=total_pages,
    )

    page_items = [
        PageProgressItem(
            page_index=p.page_index,
            doc_role=p.doc_role,  # type: ignore[arg-type]
            status="completed",
            quality_ok=p.quality_ok,
            blur_score=p.blur_score,
            width_px=p.width_px,
            height_px=p.height_px,
            user_notice=(
                None
                if p.quality_ok
                else f"Page {p.page_index + 1} looks a bit blurry. You can retake it or review the rest of your bill."
            ),
        )
        for p in pages
    ]

    facility_ctx = FacilityContext.model_validate(job.facility_context or {})
    ttl_rem = max(0, int((job.expires_at.replace(tzinfo=UTC) - datetime.now(UTC)).total_seconds()))

    report = await asyncio.to_thread(
        reconcile_packet,
        job_id,
        packet,
        page_items,
        facility_ctx,
        tariff_index,
        settings.min_extraction_confidence,
        settings.rapidfuzz_match_threshold,
        ttl_rem,
    )

    await _update_job_progress(
        db_manager,
        broker,
        job_id,
        status="reconciling",
        stage_label="Preparing your question sheet...",
        progress_pct=95,
        processed_pages=total_pages,
        total_pages=total_pages,
    )

    async with db_manager.session_factory() as session:
        db_job = await session.scalar(select(AuditJob).where(AuditJob.id == job_id))
        if db_job is None:
            return
        await session.execute(delete(AuditFindingRecord).where(AuditFindingRecord.job_id == job_id))
        for finding in report.findings:
            session.add(
                AuditFindingRecord(
                    job_id=job_id,
                    category=finding.category,
                    title=finding.title,
                    polite_question=finding.polite_question,
                    impact_inr=Decimal(finding.impact_inr),
                    confidence=finding.confidence,
                    is_statutory_nppa=finding.is_statutory_nppa,
                    is_advisory_cghs=finding.is_advisory_cghs,
                    evidence=[e.model_dump() for e in finding.evidence],
                )
            )
        db_job.status = "completed"
        db_job.stage_label = "Your question sheet is ready."
        db_job.progress_pct = 100
        db_job.processed_pages = total_pages
        db_job.bill_total_inr = Decimal(report.bill_total_inr)
        db_job.flagged_amount_inr = Decimal(report.flagged_amount_inr)
        db_job.report_payload = report.model_dump(mode="json")
        session.add(
            AuditEventLog(
                user_id=db_job.user_id,
                job_id=job_id,
                event_type="audit_completed",
                details={"findings_count": len(report.findings)},
            )
        )
        await session.commit()

    await broker.publish_event(
        EphemeralProgressEvent(
            job_id=str(job_id),
            status="completed",
            stage_label="Your question sheet is ready.",
            progress_pct=100,
            processed_pages=total_pages,
            total_pages=total_pages,
        )
    )
    PIPELINE_STAGE_LATENCY_SECONDS.labels(stage="reconcile").observe(time.perf_counter() - started)


async def mark_job_failed(
    db_manager: DatabaseManager,
    broker: QueueBroker,
    job_id: uuid.UUID,
    stage: str,
    user_message: str,
) -> None:
    DLQ_JOBS_TOTAL.labels(stage=stage).inc()
    async with db_manager.session_factory() as session:
        job = await session.scalar(select(AuditJob).where(AuditJob.id == job_id))
        total_pages = job.total_pages if job else 0
        if job is not None:
            job.status = "failed"
            job.stage_label = "We could not finish reading this scan."
            job.error_message = user_message
            await session.commit()
    await broker.publish_event(
        EphemeralProgressEvent(
            job_id=str(job_id),
            status="failed",
            stage_label="We could not finish reading this scan.",
            progress_pct=100,
            processed_pages=0,
            total_pages=total_pages,
        )
    )


class InMemoryQueueBroker:
    """In-process async worker pool running the 3-stage pipeline inside a single container."""

    def __init__(
        self,
        settings: Settings,
        db_manager: DatabaseManager,
        storage: ObjectStorageBackend,
        tariff_index: TariffIndex,
        event_hub: EphemeralAuditStore,
        redis_client: object | None = None,
    ) -> None:
        self.settings = settings
        self.db_manager = db_manager
        self.storage = storage
        self.tariff_index = tariff_index
        self.event_hub = event_hub
        self._redis = redis_client
        self._queue: asyncio.Queue[uuid.UUID] = asyncio.Queue()
        self._worker_count = 2 if settings.deploy_profile == "free_single_node" else 4
        self._workers: list[asyncio.Task[None]] = []
        self._closed = False

    async def start(self) -> None:
        if self._workers or self._closed:
            return
        for _ in range(self._worker_count):
            self._workers.append(asyncio.create_task(self._worker_loop()))

    async def enqueue_audit(self, job_id: uuid.UUID) -> None:
        await self.start()
        await self._queue.put(job_id)

    async def _worker_loop(self) -> None:
        while True:
            job_id = await self._queue.get()
            try:
                await self._run_full_pipeline(job_id)
            finally:
                self._queue.task_done()

    async def _run_full_pipeline(self, job_id: uuid.UUID) -> None:
        stage = "cv_preprocess"
        try:
            prepared = await execute_cv_stage(
                job_id, self.settings, self.db_manager, self.storage, self
            )
            stage = "ai_extract"
            packet = await execute_ai_stage(
                job_id, self.settings, self.db_manager, self.storage, self, prepared=prepared
            )
            del prepared
            gc.collect()
            stage = "reconcile"
            await execute_reconcile_stage(
                job_id, self.settings, self.db_manager, self.tariff_index, self, packet
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("In-memory worker failed on stage %s for %s: %s", stage, job_id, exc)
            await mark_job_failed(
                self.db_manager,
                self,
                job_id,
                stage=stage,
                user_message="Please retake the unclear page and try again.",
            )

    async def publish_event(self, event: EphemeralProgressEvent) -> None:
        await self.event_hub.publish_progress(event)
        if self._redis is not None:
            payload = json.dumps(
                {
                    "job_id": event.job_id,
                    "status": event.status,
                    "stage_label": event.stage_label,
                    "progress_pct": event.progress_pct,
                    "processed_pages": event.processed_pages,
                    "total_pages": event.total_pages,
                }
            )
            await self._redis.setex(
                f"audit:state:{event.job_id}",
                self.settings.ephemeral_ttl_seconds,
                payload,
            )
            await self._redis.publish(f"audit:events:{event.job_id}", payload)

    async def subscribe_events(self, job_id: str) -> AsyncIterator[str]:
        if self._redis is not None:
            pubsub = self._redis.pubsub()
            channel = f"audit:events:{job_id}"
            await pubsub.subscribe(channel)
            try:
                async for message in pubsub.listen():
                    if message and message.get("type") == "message":
                        data = message.get("data")
                        yield data.decode("utf-8") if isinstance(data, bytes) else str(data)
            finally:
                await pubsub.unsubscribe(channel)
                await pubsub.close()
            return
        async for msg in self.event_hub.subscribe_progress(job_id):
            yield msg

    async def close(self) -> None:
        self._closed = True
        for task in self._workers:
            task.cancel()
        if self._workers:
            await asyncio.gather(*self._workers, return_exceptions=True)
            self._workers.clear()


class ArqQueueBroker:
    """Production Redis + ARQ queue broker with separated worker queues and Redis Pub/Sub SSE."""

    def __init__(self, redis_client: object, arq_pool: object) -> None:
        self._redis = redis_client
        self._arq_pool = arq_pool

    async def enqueue_audit(self, job_id: uuid.UUID) -> None:
        QUEUE_DEPTH.labels(queue=QUEUE_CV_PREPROCESS).inc()
        await self._arq_pool.enqueue_job(
            "task_cv_preprocess",
            str(job_id),
            _queue_name=QUEUE_CV_PREPROCESS,
        )

    async def enqueue_ai(self, job_id: uuid.UUID) -> None:
        QUEUE_DEPTH.labels(queue=QUEUE_AI_EXTRACT).inc()
        await self._arq_pool.enqueue_job(
            "task_ai_extract",
            str(job_id),
            _queue_name=QUEUE_AI_EXTRACT,
        )

    async def enqueue_reconcile(self, job_id: uuid.UUID, packet_json: str) -> None:
        QUEUE_DEPTH.labels(queue=QUEUE_RECONCILE).inc()
        await self._arq_pool.enqueue_job(
            "task_reconcile",
            str(job_id),
            packet_json,
            _queue_name=QUEUE_RECONCILE,
        )

    async def push_dlq(self, job_id: uuid.UUID, stage: str, error: str) -> None:
        payload = json.dumps({"job_id": str(job_id), "stage": stage, "error": error})
        await self._redis.lpush(QUEUE_DLQ, payload)

    async def publish_event(self, event: EphemeralProgressEvent) -> None:
        payload = json.dumps(
            {
                "job_id": event.job_id,
                "status": event.status,
                "stage_label": event.stage_label,
                "progress_pct": event.progress_pct,
                "processed_pages": event.processed_pages,
                "total_pages": event.total_pages,
            }
        )
        await self._redis.publish(f"audit:events:{event.job_id}", payload)

    async def subscribe_events(self, job_id: str) -> AsyncIterator[str]:
        pubsub = self._redis.pubsub()
        channel = f"audit:events:{job_id}"
        await pubsub.subscribe(channel)
        try:
            async for message in pubsub.listen():
                if message and message.get("type") == "message":
                    data = message.get("data")
                    yield data.decode("utf-8") if isinstance(data, bytes) else str(data)
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.close()

    async def close(self) -> None:
        await self._arq_pool.close()
        await self._redis.aclose()


def build_queue_broker(
    settings: Settings | None = None,
    db_manager: DatabaseManager | None = None,
    storage: ObjectStorageBackend | None = None,
    tariff_index: TariffIndex | None = None,
    event_hub: EphemeralAuditStore | None = None,
    redis_client: object | None = None,
    arq_pool: object | None = None,
) -> QueueBroker:
    cfg = settings or get_settings()
    if (
        cfg.deploy_profile == "enterprise"
        and cfg.queue_backend == "arq"
        and redis_client is not None
        and arq_pool is not None
    ):
        return ArqQueueBroker(redis_client=redis_client, arq_pool=arq_pool)
    assert db_manager is not None and storage is not None and tariff_index is not None
    return InMemoryQueueBroker(
        settings=cfg,
        db_manager=db_manager,
        storage=storage,
        tariff_index=tariff_index,
        event_hub=event_hub or EphemeralAuditStore(cfg.ephemeral_ttl_seconds),
        redis_client=redis_client,
    )
