from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.extraction import BoundingBox2D, DocRole


class StrictAuditModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


CityTier = Literal["X", "Y", "Z"]
WardCategory = Literal["general", "semi_private", "private"]
JobStatus = Literal[
    "queued",
    "preprocessing",
    "extracting",
    "reconciling",
    "completed",
    "failed",
    "purged",
]
FindingCategory = Literal[
    "arithmetic_mismatch",
    "total_mismatch",
    "exact_duplicate",
    "temporal_ward_mismatch",
    "temporal_device_mismatch",
    "lab_unbundling",
    "nppa_statutory_check",
    "cghs_advisory_reference",
]


class FacilityContext(StrictAuditModel):
    city_tier: CityTier = "Y"
    is_nabh: bool = False
    ward_category: WardCategory = "semi_private"


class PageProgressItem(StrictAuditModel):
    page_index: int = Field(ge=0)
    doc_role: DocRole
    status: str
    quality_ok: bool = True
    blur_score: float = 0.0
    width_px: int = 0
    height_px: int = 0
    user_notice: str | None = None


class EvidenceRef(StrictAuditModel):
    doc_role: DocRole
    page_index: int = Field(ge=0)
    line_index: int | None = Field(default=None, ge=1)
    bbox: BoundingBox2D
    excerpt: str = Field(min_length=1, max_length=400)


class AuditFinding(StrictAuditModel):
    id: str
    category: FindingCategory
    title: str = Field(min_length=1, max_length=240)
    polite_question: str = Field(min_length=1, max_length=600)
    explanation: str = Field(min_length=1, max_length=600)
    impact_inr: str
    confidence: float = Field(ge=0.0, le=1.0)
    is_statutory_nppa: bool = False
    is_advisory_cghs: bool = False
    evidence: list[EvidenceRef] = Field(default_factory=list)


class QuestionSheetItem(StrictAuditModel):
    rank: int = Field(ge=1)
    finding_id: str
    heading: str
    question_text: str
    citation_label: str
    amount_in_question_inr: str
    is_statutory_nppa: bool = False
    is_advisory_cghs: bool = False


class QuestionSheetResponse(StrictAuditModel):
    job_id: uuid.UUID
    generated_at: str
    bill_total_inr: str
    flagged_total_inr: str
    top_questions: list[QuestionSheetItem] = Field(default_factory=list)
    clean_bill_summary: str | None = None
    disclaimer: str = (
        "This sheet highlights billing and timeline questions for clarification with the hospital "
        "billing desk. It is not medical, legal, or regulatory advice."
    )


class AuditLineSummary(StrictAuditModel):
    page_index: int
    line_index: int
    description: str
    service_date: str | None = None
    category: str
    qty: str | None = None
    unit_rate: str | None = None
    line_total: str | None = None
    bbox: BoundingBox2D
    confidence: float


class AuditJobCreated(StrictAuditModel):
    job_id: uuid.UUID
    status: JobStatus
    stage_label: str
    total_pages: int
    expires_at: str


class AuditStatusResponse(StrictAuditModel):
    job_id: uuid.UUID
    status: JobStatus
    stage_label: str
    progress_pct: int = Field(ge=0, le=100)
    processed_pages: int = Field(ge=0)
    total_pages: int = Field(ge=0)
    pages: list[PageProgressItem] = Field(default_factory=list)
    ttl_seconds_remaining: int = Field(ge=0)
    error_message: str | None = None


class AuditReportResponse(StrictAuditModel):
    job_id: uuid.UUID
    status: JobStatus
    facility_context: FacilityContext
    bill_total_inr: str
    flagged_amount_inr: str
    suppressed_low_confidence_count: int = Field(default=0, ge=0)
    pages: list[PageProgressItem] = Field(default_factory=list)
    findings: list[AuditFinding] = Field(default_factory=list)
    line_items: list[AuditLineSummary] = Field(default_factory=list)
    question_sheet: QuestionSheetResponse
    ttl_seconds_remaining: int = Field(ge=0)
