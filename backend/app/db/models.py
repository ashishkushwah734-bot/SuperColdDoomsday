import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    audit_jobs: Mapped[list["AuditJob"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    family_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    user: Mapped[User] = relationship(back_populates="refresh_tokens")

    __table_args__ = (Index("ix_refresh_tokens_user_expires", "user_id", "expires_at"),)


class AuditJob(Base):
    __tablename__ = "audit_jobs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    stage_label: Mapped[str] = mapped_column(
        String(120), nullable=False, default="Preparing your documents..."
    )
    progress_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_pages: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    processed_pages: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    facility_context: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    dpdp_consent_accepted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    bill_total_inr: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    flagged_amount_inr: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    report_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[User] = relationship(back_populates="audit_jobs")
    pages: Mapped[list["AuditPage"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )
    line_items: Mapped[list["ExtractedLineItem"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )
    findings: Mapped[list["AuditFindingRecord"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_audit_jobs_user_created", "user_id", "created_at"),
        Index("ix_audit_jobs_user_idem", "user_id", "idempotency_key"),
        Index("ix_audit_jobs_expires_purged", "expires_at", "purged_at"),
        Index("ix_audit_jobs_status", "status"),
    )


class AuditPage(Base):
    __tablename__ = "audit_pages"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("audit_jobs.id", ondelete="CASCADE"), nullable=False
    )
    page_index: Mapped[int] = mapped_column(Integer, nullable=False)
    doc_role: Mapped[str] = mapped_column(String(32), nullable=False, default="itemized_bill")
    raw_object_key: Mapped[str] = mapped_column(String(512), nullable=False)
    cleaned_object_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    blur_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    glare_ratio: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    quality_ok: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    width_px: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    height_px: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    job: Mapped[AuditJob] = relationship(back_populates="pages")

    __table_args__ = (Index("ix_audit_pages_job_index", "job_id", "page_index", unique=True),)


class ExtractedLineItem(Base):
    __tablename__ = "extracted_line_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("audit_jobs.id", ondelete="CASCADE"), nullable=False
    )
    page_index: Mapped[int] = mapped_column(Integer, nullable=False)
    line_index: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_description: Mapped[str] = mapped_column(String(500), nullable=False)
    service_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="other")
    qty_raw: Mapped[str | None] = mapped_column(String(64), nullable=True)
    unit_rate_raw: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tax_raw: Mapped[str | None] = mapped_column(String(64), nullable=True)
    line_total_raw: Mapped[str | None] = mapped_column(String(64), nullable=True)
    bbox: Mapped[list[int]] = mapped_column(JSON, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    job: Mapped[AuditJob] = relationship(back_populates="line_items")

    __table_args__ = (Index("ix_extracted_job_page", "job_id", "page_index", "line_index"),)


class AuditFindingRecord(Base):
    __tablename__ = "audit_findings"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("audit_jobs.id", ondelete="CASCADE"), nullable=False
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    polite_question: Mapped[str] = mapped_column(Text, nullable=False)
    impact_inr: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    is_statutory_nppa: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_advisory_cghs: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    evidence: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)

    job: Mapped[AuditJob] = relationship(back_populates="findings")

    __table_args__ = (Index("ix_audit_findings_job_id", "job_id"),)


class AuditEventLog(Base):
    __tablename__ = "audit_event_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True, index=True)
    job_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (Index("ix_audit_event_logs_created", "created_at"),)


class NppaCeiling(Base):
    __tablename__ = "nppa_ceilings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    item_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    generic_name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    ceiling_price_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit_label: Mapped[str] = mapped_column(String(64), nullable=False)
    gst_applicable_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("5.00")
    )
    dpco_notification_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    effective_date: Mapped[str] = mapped_column(String(32), nullable=False)


class CghsPackage(Base):
    __tablename__ = "cghs_packages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cghs_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    procedure_name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    specialty: Mapped[str] = mapped_column(String(128), nullable=False)
    base_rate_tier_x_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    tier_y_multiplier: Mapped[Decimal] = mapped_column(
        Numeric(5, 3), nullable=False, default=Decimal("0.900")
    )
    tier_z_multiplier: Mapped[Decimal] = mapped_column(
        Numeric(5, 3), nullable=False, default=Decimal("0.800")
    )
    non_nabh_discount_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("15.00")
    )
    ward_general_adj_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("-5.00")
    )
    ward_private_adj_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("5.00")
    )
    om_reference: Mapped[str] = mapped_column(String(128), nullable=False)
