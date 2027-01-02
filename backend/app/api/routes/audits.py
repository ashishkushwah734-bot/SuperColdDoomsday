import asyncio
import json
import uuid
from datetime import UTC, datetime, timedelta

from backend.app.core.metrics import ACTIVE_SSE_STREAMS, RATE_LIMIT_REJECTIONS_TOTAL
from backend.app.core.rate_limit import enforce_rate_limit
from backend.app.core.security import AuthenticatedPrincipal, require_roles
from backend.app.core.upload_guard import sanitize_upload_bytes
from backend.app.cv import crop_bbox_region
from backend.app.db.models import AuditEventLog, AuditJob, AuditPage
from backend.app.schemas.audit import (
    AuditJobCreated,
    AuditReportResponse,
    AuditStatusResponse,
    FacilityContext,
    PageProgressItem,
    QuestionSheetResponse,
)
from backend.app.schemas.extraction import BoundingBox2D, DocRole
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/audits", tags=["audits"])

_VALID_ROLES: set[str] = {"itemized_bill", "discharge_summary", "pharmacy_receipt"}


async def get_db(request: Request):
    async with request.app.state.db.session_factory() as session:
        yield session


async def _load_owned_job(
    db: AsyncSession,
    job_id: uuid.UUID,
    principal: AuthenticatedPrincipal,
) -> AuditJob:
    job = await db.scalar(select(AuditJob).where(AuditJob.id == job_id))
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit session not found")
    if job.user_id != principal.user_id and principal.role not in {"auditor", "admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    if job.purged_at is not None or job.status == "purged":
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This scan has already been deleted for your privacy.",
        )
    exp = job.expires_at if job.expires_at.tzinfo else job.expires_at.replace(tzinfo=UTC)
    if exp <= datetime.now(UTC):
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This scan expired automatically under the privacy retention timer.",
        )
    return job


@router.post("", response_model=AuditJobCreated, status_code=status.HTTP_202_ACCEPTED)
async def create_audit_job(
    request: Request,
    files: list[UploadFile] = File(...),
    dpdp_consent_accepted: bool = Form(...),
    page_roles_json: str = Form(default="[]"),
    facility_context_json: str = Form(default="{}"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    principal: AuthenticatedPrincipal = Depends(require_roles("user", "auditor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> AuditJobCreated:
    settings = request.app.state.settings
    try:
        await enforce_rate_limit(
            request,
            scope="upload",
            limit=settings.rate_limit_upload_per_min,
            subject=str(principal.user_id),
        )
    except HTTPException:
        RATE_LIMIT_REJECTIONS_TOTAL.labels(scope="upload").inc()
        raise

    if not dpdp_consent_accepted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please confirm the privacy consent notice before uploading.",
        )

    if not files or len(files) > settings.max_upload_pages:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Please upload between 1 and {settings.max_upload_pages} pages.",
        )

    if idempotency_key:
        existing = await db.scalar(
            select(AuditJob).where(
                AuditJob.user_id == principal.user_id,
                AuditJob.idempotency_key == idempotency_key.strip()[:128],
                AuditJob.purged_at.is_(None),
            )
        )
        if existing is not None:
            exp = (
                existing.expires_at
                if existing.expires_at.tzinfo
                else existing.expires_at.replace(tzinfo=UTC)
            )
            return AuditJobCreated(
                job_id=existing.id,
                status=existing.status,  # type: ignore[arg-type]
                stage_label=existing.stage_label,
                total_pages=existing.total_pages,
                expires_at=exp.isoformat(),
            )

    try:
        facility_ctx = FacilityContext.model_validate_json(facility_context_json)
        raw_roles = json.loads(page_roles_json)
        if not isinstance(raw_roles, list):
            raise ValueError("page_roles_json must be a list")
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid upload options provided.",
        ) from exc

    job_id = uuid.uuid4()
    now = datetime.now(UTC)
    expires_at = now + timedelta(hours=settings.artifact_ttl_hours)

    storage = request.app.state.storage
    page_records: list[AuditPage] = []

    for idx, upload in enumerate(files):
        raw_bytes = await upload.read()
        sanitized = sanitize_upload_bytes(
            raw_bytes,
            max_bytes=settings.max_upload_bytes_per_file,
            max_pixels=settings.max_image_pixels,
        )
        role_hint = str(raw_roles[idx]) if idx < len(raw_roles) else "itemized_bill"
        doc_role: DocRole = role_hint if role_hint in _VALID_ROLES else "itemized_bill"  # type: ignore[assignment]
        ext = "pdf" if sanitized.detected_format == "pdf" else "jpg"
        object_key = f"jobs/{job_id}/raw/page_{idx}.{ext}"
        await storage.put_encrypted(object_key, sanitized.content, aad=str(job_id))

        page_records.append(
            AuditPage(
                job_id=job_id,
                page_index=idx,
                doc_role=doc_role,
                raw_object_key=object_key,
                width_px=sanitized.width_px,
                height_px=sanitized.height_px,
                status="queued",
            )
        )

    job = AuditJob(
        id=job_id,
        user_id=principal.user_id,
        idempotency_key=idempotency_key.strip()[:128] if idempotency_key else None,
        status="queued",
        stage_label="Cleaning up scan...",
        progress_pct=5,
        total_pages=len(page_records),
        processed_pages=0,
        facility_context=facility_ctx.model_dump(),
        dpdp_consent_accepted=True,
        expires_at=expires_at,
    )
    db.add(job)
    for page_rec in page_records:
        db.add(page_rec)
    db.add(
        AuditEventLog(
            user_id=principal.user_id,
            job_id=job_id,
            event_type="audit_created",
            request_id=getattr(request.state, "request_id", None),
            details={"total_pages": len(page_records)},
        )
    )
    await db.commit()

    await request.app.state.broker.enqueue_audit(job_id)

    return AuditJobCreated(
        job_id=job_id,
        status="queued",
        stage_label="Cleaning up scan...",
        total_pages=len(page_records),
        expires_at=expires_at.isoformat(),
    )


@router.get("/{job_id}/status", response_model=AuditStatusResponse)
async def get_audit_status(
    job_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_roles("user", "auditor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> AuditStatusResponse:
    job = await _load_owned_job(db, job_id, principal)
    pages = list(
        (
            await db.scalars(
                select(AuditPage).where(AuditPage.job_id == job_id).order_by(AuditPage.page_index)
            )
        ).all()
    )
    exp = job.expires_at if job.expires_at.tzinfo else job.expires_at.replace(tzinfo=UTC)
    ttl_rem = max(0, int((exp - datetime.now(UTC)).total_seconds()))

    return AuditStatusResponse(
        job_id=job.id,
        status=job.status,  # type: ignore[arg-type]
        stage_label=job.stage_label,
        progress_pct=job.progress_pct,
        processed_pages=job.processed_pages,
        total_pages=job.total_pages,
        pages=[
            PageProgressItem(
                page_index=p.page_index,
                doc_role=p.doc_role,  # type: ignore[arg-type]
                status=p.status,
                quality_ok=p.quality_ok,
                blur_score=p.blur_score,
                width_px=p.width_px,
                height_px=p.height_px,
                user_notice=(
                    None
                    if p.quality_ok
                    else f"Page {p.page_index + 1} looks a bit blurry. Retake it or continue anyway."
                ),
            )
            for p in pages
        ],
        ttl_seconds_remaining=ttl_rem,
        error_message=job.error_message,
    )


@router.get("/{job_id}/events")
async def stream_audit_events(
    job_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_roles("user", "auditor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    job = await _load_owned_job(db, job_id, principal)
    broker = request.app.state.broker

    initial_snapshot = json.dumps(
        {
            "job_id": str(job.id),
            "status": job.status,
            "stage_label": job.stage_label,
            "progress_pct": job.progress_pct,
            "processed_pages": job.processed_pages,
            "total_pages": job.total_pages,
        }
    )
    already_done = job.status in {"completed", "failed"}

    async def event_generator():
        ACTIVE_SSE_STREAMS.inc()
        last_payload = initial_snapshot
        sub_iter = broker.subscribe_events(str(job_id)).__aiter__()
        pending_next: asyncio.Task[str] | None = None
        try:
            yield f"data: {initial_snapshot}\n\n"
            if already_done:
                return
            pending_next = asyncio.create_task(sub_iter.__anext__())
            while True:
                if await request.is_disconnected():
                    break
                done, _ = await asyncio.wait({pending_next}, timeout=3.0)
                if pending_next in done:
                    try:
                        raw_msg = pending_next.result()
                    except StopAsyncIteration:
                        break
                    last_payload = raw_msg
                    yield f"data: {raw_msg}\n\n"
                    try:
                        parsed = json.loads(raw_msg)
                        if parsed.get("status") in {"completed", "failed", "purged"}:
                            break
                    except json.JSONDecodeError:
                        pass
                    pending_next = asyncio.create_task(sub_iter.__anext__())
                else:
                    # Keep proxy streams warm without cancelling sub_iter on timeout.
                    yield ": keepalive\n\n"
                    async with request.app.state.db.session_factory() as poll_db:
                        cur = await poll_db.scalar(select(AuditJob).where(AuditJob.id == job_id))
                    if cur is None:
                        break
                    snap = json.dumps(
                        {
                            "job_id": str(cur.id),
                            "status": cur.status,
                            "stage_label": cur.stage_label,
                            "progress_pct": cur.progress_pct,
                            "processed_pages": cur.processed_pages,
                            "total_pages": cur.total_pages,
                        }
                    )
                    if snap != last_payload:
                        last_payload = snap
                        yield f"data: {snap}\n\n"
                    if cur.status in {"completed", "failed", "purged"}:
                        break
        finally:
            if pending_next is not None and not pending_next.done():
                pending_next.cancel()
            if pending_next is not None:
                await asyncio.gather(pending_next, return_exceptions=True)
            ACTIVE_SSE_STREAMS.dec()
            aclose = getattr(sub_iter, "aclose", None)
            if callable(aclose):
                try:
                    await aclose()
                except RuntimeError:
                    pass

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{job_id}/report", response_model=AuditReportResponse)
async def get_audit_report(
    job_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_roles("user", "auditor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> AuditReportResponse:
    job = await _load_owned_job(db, job_id, principal)
    if job.status != "completed" or not job.report_payload:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your audit is still processing.",
        )
    report = AuditReportResponse.model_validate(job.report_payload)
    exp = job.expires_at if job.expires_at.tzinfo else job.expires_at.replace(tzinfo=UTC)
    ttl_rem = max(0, int((exp - datetime.now(UTC)).total_seconds()))
    return report.model_copy(update={"ttl_seconds_remaining": ttl_rem})


@router.get("/{job_id}/question-sheet", response_model=QuestionSheetResponse)
async def get_question_sheet(
    job_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_roles("user", "auditor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> QuestionSheetResponse:
    report = await get_audit_report(job_id, principal, db)
    return report.question_sheet


@router.get("/{job_id}/pages/{page_index}/image")
async def get_page_image(
    job_id: uuid.UUID,
    page_index: int,
    request: Request,
    crop: str | None = Query(default=None, description="Optional ymin,xmin,ymax,xmax in [0,1000]"),
    principal: AuthenticatedPrincipal = Depends(require_roles("user", "auditor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await _load_owned_job(db, job_id, principal)
    page = await db.scalar(
        select(AuditPage).where(AuditPage.job_id == job_id, AuditPage.page_index == page_index)
    )
    if page is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found")

    storage = request.app.state.storage
    key = page.cleaned_object_key or page.raw_object_key
    img_bytes = await storage.get_decrypted(key, aad=str(job_id))
    if img_bytes is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image unavailable")

    if key.endswith(".pdf"):
        return Response(content=img_bytes, media_type="application/pdf")

    if crop:
        try:
            parts = [int(v.strip()) for v in crop.split(",")]
            if len(parts) != 4:
                raise ValueError("Expected 4 coordinates")
            bbox = BoundingBox2D(ymin=parts[0], xmin=parts[1], ymax=parts[2], xmax=parts[3])
            img_bytes = await asyncio.to_thread(crop_bbox_region, img_bytes, bbox)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid crop coordinates",
            ) from exc

    return Response(content=img_bytes, media_type="image/jpeg")


@router.get("/{job_id}/pages/{page_index}/proof-url")
async def get_proof_presigned_url(
    job_id: uuid.UUID,
    page_index: int,
    request: Request,
    crop: str = Query(..., description="ymin,xmin,ymax,xmax in [0,1000]"),
    principal: AuthenticatedPrincipal = Depends(require_roles("user", "auditor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str | int | None]:
    await _load_owned_job(db, job_id, principal)
    page = await db.scalar(
        select(AuditPage).where(AuditPage.job_id == job_id, AuditPage.page_index == page_index)
    )
    if page is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found")

    try:
        parts = [int(v.strip()) for v in crop.split(",")]
        if len(parts) != 4:
            raise ValueError("Expected 4 coordinates")
        bbox = BoundingBox2D(ymin=parts[0], xmin=parts[1], ymax=parts[2], xmax=parts[3])
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid crop coordinates",
        ) from exc

    settings = request.app.state.settings
    if settings.storage_backend not in {"s3", "supabase"}:
        return {"url": None, "expires_in": 0}

    storage = request.app.state.storage
    key = page.cleaned_object_key or page.raw_object_key
    if key.endswith(".pdf"):
        return {"url": None, "expires_in": 0}

    proof_key = (
        f"jobs/{job_id}/proofs/p{page_index}_{bbox.ymin}_{bbox.xmin}_{bbox.ymax}_{bbox.xmax}.jpg"
    )
    existing_url = await storage.generate_presigned_get_url(
        proof_key, expires_seconds=settings.presigned_url_ttl_seconds
    )
    raw_img = await storage.get_decrypted(key, aad=str(job_id))
    if raw_img is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image unavailable")
    cropped = await asyncio.to_thread(crop_bbox_region, raw_img, bbox)
    await storage.put_proof_crop(proof_key, cropped)
    presigned = await storage.generate_presigned_get_url(
        proof_key, expires_seconds=settings.presigned_url_ttl_seconds
    )
    return {
        "url": presigned or existing_url,
        "expires_in": settings.presigned_url_ttl_seconds,
    }


@router.delete("/{job_id}", status_code=status.HTTP_200_OK)
async def purge_audit_job(
    job_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_roles("user", "auditor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    job = await _load_owned_job(db, job_id, principal)
    storage = request.app.state.storage
    await storage.delete_prefix(f"jobs/{job_id}/")
    await db.execute(delete(AuditPage).where(AuditPage.job_id == job_id))
    job.status = "purged"
    job.purged_at = datetime.now(UTC)
    job.report_payload = None
    db.add(
        AuditEventLog(
            user_id=principal.user_id,
            job_id=job_id,
            event_type="audit_purged",
            request_id=getattr(request.state, "request_id", None),
        )
    )
    await db.commit()
    return {"status": "purged", "job_id": str(job_id)}
