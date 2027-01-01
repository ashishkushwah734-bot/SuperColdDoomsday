from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictExtractionModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BoundingBox2D(StrictExtractionModel):
    ymin: int = Field(ge=0, le=1000)
    xmin: int = Field(ge=0, le=1000)
    ymax: int = Field(ge=0, le=1000)
    xmax: int = Field(ge=0, le=1000)

    @model_validator(mode="after")
    def validate_bounds(self) -> "BoundingBox2D":
        if self.ymin >= self.ymax or self.xmin >= self.xmax:
            raise ValueError("Bounding box requires ymin < ymax and xmin < xmax")
        return self

    def as_list(self) -> list[int]:
        return [self.ymin, self.xmin, self.ymax, self.xmax]


DocRole = Literal["itemized_bill", "discharge_summary", "pharmacy_receipt", "unreadable"]
ItemCategory = Literal[
    "room_bed",
    "icu_care",
    "diagnostic_lab",
    "pharmacy",
    "consumable",
    "implant_stent",
    "procedure_surgery",
    "doctor_visit",
    "other",
]


class PageClassification(StrictExtractionModel):
    page_index: int = Field(ge=0)
    doc_role: DocRole
    orientation_degrees: Literal[0, 90, 180, 270] = 0
    readability_confidence: float = Field(ge=0.0, le=1.0)


class BillLineItem(StrictExtractionModel):
    page_index: int = Field(ge=0)
    line_index: int = Field(ge=1)
    raw_description: str = Field(min_length=1, max_length=500)
    service_date: str | None = Field(default=None, max_length=32)
    category: ItemCategory = "other"
    qty_raw: str | None = Field(default=None, max_length=64)
    unit_rate_raw: str | None = Field(default=None, max_length=64)
    tax_raw: str | None = Field(default=None, max_length=64)
    discount_raw: str | None = Field(default=None, max_length=64)
    line_total_raw: str | None = Field(default=None, max_length=64)
    bbox: BoundingBox2D
    confidence: float = Field(ge=0.0, le=1.0)


class PrintedTotals(StrictExtractionModel):
    page_index: int = Field(ge=0)
    subtotal_raw: str | None = Field(default=None, max_length=64)
    tax_total_raw: str | None = Field(default=None, max_length=64)
    discount_total_raw: str | None = Field(default=None, max_length=64)
    grand_total_raw: str | None = Field(default=None, max_length=64)
    bbox: BoundingBox2D | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


MilestoneType = Literal[
    "admission",
    "icu_in",
    "icu_out",
    "ward_transfer",
    "device_start",
    "device_removal",
    "procedure",
    "discharge",
]


class ClinicalMilestone(StrictExtractionModel):
    milestone_type: MilestoneType
    timestamp_iso: str = Field(min_length=4, max_length=64)
    ward_or_device: str | None = Field(default=None, max_length=128)
    source_quote: str = Field(min_length=1, max_length=400)
    page_index: int = Field(ge=0)
    bbox: BoundingBox2D
    confidence: float = Field(ge=0.0, le=1.0)


class ClinicalTimeline(StrictExtractionModel):
    admission_ts: str | None = None
    icu_in_ts: str | None = None
    icu_out_ts: str | None = None
    ward_transfer_ts: str | None = None
    discharge_ts: str | None = None
    milestones: list[ClinicalMilestone] = Field(default_factory=list)


class TokenUsageTelemetry(StrictExtractionModel):
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    estimated_cost_usd: str = "0.0000"


class ExtractedPacket(StrictExtractionModel):
    classifications: list[PageClassification] = Field(default_factory=list)
    line_items: list[BillLineItem] = Field(default_factory=list)
    printed_totals: list[PrintedTotals] = Field(default_factory=list)
    clinical_timeline: ClinicalTimeline = Field(default_factory=ClinicalTimeline)
    telemetry: TokenUsageTelemetry = Field(default_factory=TokenUsageTelemetry)
