import asyncio
import secrets
import time
from decimal import Decimal
from typing import Protocol

from backend.app.ai.prompts import (
    BILL_EXTRACTION_SYSTEM_PROMPT,
    DISCHARGE_TIMELINE_SYSTEM_PROMPT,
    build_bill_chunk_prompt,
    build_discharge_chunk_prompt,
)
from backend.app.core.config import Settings, get_settings
from backend.app.schemas.extraction import (
    BillLineItem,
    BoundingBox2D,
    ClinicalMilestone,
    ClinicalTimeline,
    DocRole,
    ExtractedPacket,
    PageClassification,
    PrintedTotals,
    TokenUsageTelemetry,
)
from google import genai
from google.genai import types
from pydantic import BaseModel, ConfigDict, Field


class CircuitBreakerOpenError(RuntimeError):
    pass


def _is_non_retryable_api_error(exc: Exception) -> bool:
    upper = str(exc).upper()
    if "RESOURCE_EXHAUSTED" in upper and (
        "PERDAY" in upper or "GENERATEREQUESTSPERDAY" in upper or "FREE_TIER" in upper
    ):
        return True
    return "INVALID_ARGUMENT" in upper or "PERMISSION_DENIED" in upper or "NOT_FOUND" in upper


class BillChunkResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    line_items: list[BillLineItem] = Field(default_factory=list)
    printed_totals: list[PrintedTotals] = Field(default_factory=list)


class DischargeChunkResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    admission_ts: str | None = None
    icu_in_ts: str | None = None
    icu_out_ts: str | None = None
    ward_transfer_ts: str | None = None
    discharge_ts: str | None = None
    milestones: list[ClinicalMilestone] = Field(default_factory=list)


class TokenBucketRateLimiter:
    def __init__(self, rate_per_sec: float, capacity: int | None = None) -> None:
        self._rate = max(0.1, rate_per_sec)
        self._capacity = float(capacity or max(1, int(rate_per_sec * 2)))
        self._tokens = self._capacity
        self._updated = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        while True:
            async with self._lock:
                now = time.monotonic()
                elapsed = now - self._updated
                self._tokens = min(self._capacity, self._tokens + elapsed * self._rate)
                self._updated = now
                if self._tokens >= 1.0:
                    self._tokens -= 1.0
                    return
                wait_seconds = (1.0 - self._tokens) / self._rate
            await asyncio.sleep(min(wait_seconds, 1.0))


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, reset_timeout_seconds: float = 30.0) -> None:
        self._threshold = max(1, failure_threshold)
        self._reset_timeout = max(1.0, reset_timeout_seconds)
        self._failures = 0
        self._opened_at: float | None = None
        self._lock = asyncio.Lock()

    async def before_call(self) -> None:
        async with self._lock:
            if self._opened_at is None:
                return
            if time.monotonic() - self._opened_at >= self._reset_timeout:
                # Half-open probe: allow one call to test upstream recovery.
                self._opened_at = None
                self._failures = self._threshold - 1
                return
            raise CircuitBreakerOpenError("AI extraction circuit breaker is open")

    async def record_success(self) -> None:
        async with self._lock:
            self._failures = 0
            self._opened_at = None

    async def record_failure(self) -> None:
        async with self._lock:
            self._failures += 1
            if self._failures >= self._threshold:
                self._opened_at = time.monotonic()


class ExtractionProvider(Protocol):
    async def extract_packet(
        self,
        pages: list[tuple[int, DocRole, bytes]],
        classifications: list[PageClassification],
    ) -> ExtractedPacket: ...


def _estimate_cost_usd(input_tokens: int, output_tokens: int) -> str:
    cost = (Decimal(input_tokens) / Decimal("1000000")) * Decimal("0.30") + (
        Decimal(output_tokens) / Decimal("1000000")
    ) * Decimal("2.50")
    return f"{cost:.4f}"


class GeminiExtractionClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        api_key = self.settings.gemini_api_key.get_secret_value().strip()
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required when EXTRACTION_PROVIDER=gemini")
        self._client = genai.Client(api_key=api_key)
        self._rate_limiter = TokenBucketRateLimiter(self.settings.gemini_rate_limit_rps)
        self._circuit = CircuitBreaker(
            failure_threshold=self.settings.gemini_circuit_breaker_threshold,
            reset_timeout_seconds=self.settings.gemini_circuit_breaker_reset_seconds,
        )
        self._semaphore = asyncio.Semaphore(self.settings.gemini_max_concurrent_chunks)

    async def _invoke_structured(
        self,
        system_instruction: str,
        prompt_text: str,
        image_chunks: list[bytes],
        schema_cls: type[BaseModel],
    ) -> tuple[BaseModel, int, int]:
        parts: list[object] = [prompt_text]
        for img_bytes in image_chunks:
            parts.append(types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"))

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            response_json_schema=schema_cls.model_json_schema(),
            temperature=0.0,
        )

        last_exc: Exception | None = None
        for attempt in range(3):
            await self._circuit.before_call()
            await self._rate_limiter.acquire()
            try:
                async with self._semaphore:
                    response = await asyncio.wait_for(
                        self._client.aio.models.generate_content(
                            model=self.settings.gemini_model_name,
                            contents=parts,
                            config=config,
                        ),
                        timeout=self.settings.gemini_request_timeout_seconds,
                    )
                if not response.text:
                    raise ValueError("Empty JSON response from Gemini")
                parsed = schema_cls.model_validate_json(response.text)
                usage = getattr(response, "usage_metadata", None)
                in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
                out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
                await self._circuit.record_success()
                return parsed, in_tok, out_tok
            except Exception as exc:
                last_exc = exc
                await self._circuit.record_failure()
                if _is_non_retryable_api_error(exc):
                    raise
                if attempt < 2:
                    backoff = (0.6 * (2**attempt)) + secrets.SystemRandom().uniform(0.05, 0.35)
                    await asyncio.sleep(backoff)

        assert last_exc is not None
        raise last_exc

    async def _extract_bill_chunk(
        self,
        chunk: list[tuple[int, bytes]],
    ) -> tuple[list[BillLineItem], list[PrintedTotals], int, int]:
        indices = [idx for idx, _ in chunk]
        imgs = [data for _, data in chunk]
        try:
            parsed, in_tok, out_tok = await self._invoke_structured(
                BILL_EXTRACTION_SYSTEM_PROMPT,
                build_bill_chunk_prompt(indices),
                imgs,
                BillChunkResponse,
            )
            assert isinstance(parsed, BillChunkResponse)
            return parsed.line_items, parsed.printed_totals, in_tok, out_tok
        except Exception:
            if len(chunk) == 1:
                raise
            # Split multi-page failures into single-page calls before failing.
            lines: list[BillLineItem] = []
            totals: list[PrintedTotals] = []
            total_in = 0
            total_out = 0
            for single in chunk:
                s_lines, s_totals, i_tok, o_tok = await self._extract_bill_chunk([single])
                lines.extend(s_lines)
                totals.extend(s_totals)
                total_in += i_tok
                total_out += o_tok
            return lines, totals, total_in, total_out

    async def extract_packet(
        self,
        pages: list[tuple[int, DocRole, bytes]],
        classifications: list[PageClassification],
    ) -> ExtractedPacket:
        bill_pages = [
            (idx, data)
            for idx, role, data in pages
            if role in {"itemized_bill", "pharmacy_receipt"}
        ]
        discharge_pages = [(idx, data) for idx, role, data in pages if role == "discharge_summary"]

        chunk_size = self.settings.gemini_chunk_page_size
        bill_chunks = [
            bill_pages[i : i + chunk_size] for i in range(0, len(bill_pages), chunk_size)
        ]

        bill_tasks = [self._extract_bill_chunk(chunk) for chunk in bill_chunks]
        bill_results = await asyncio.gather(*bill_tasks) if bill_tasks else []

        all_lines: list[BillLineItem] = []
        all_totals: list[PrintedTotals] = []
        total_in = 0
        total_out = 0
        for lines, totals, in_tok, out_tok in bill_results:
            all_lines.extend(lines)
            all_totals.extend(totals)
            total_in += in_tok
            total_out += out_tok

        timeline = ClinicalTimeline()
        if discharge_pages:
            indices = [idx for idx, _ in discharge_pages]
            imgs = [data for _, data in discharge_pages]
            parsed, in_tok, out_tok = await self._invoke_structured(
                DISCHARGE_TIMELINE_SYSTEM_PROMPT,
                build_discharge_chunk_prompt(indices),
                imgs,
                DischargeChunkResponse,
            )
            assert isinstance(parsed, DischargeChunkResponse)
            total_in += in_tok
            total_out += out_tok
            timeline = ClinicalTimeline(
                admission_ts=parsed.admission_ts,
                icu_in_ts=parsed.icu_in_ts,
                icu_out_ts=parsed.icu_out_ts,
                ward_transfer_ts=parsed.ward_transfer_ts,
                discharge_ts=parsed.discharge_ts,
                milestones=parsed.milestones,
            )

        return ExtractedPacket(
            classifications=classifications,
            line_items=all_lines,
            printed_totals=all_totals,
            clinical_timeline=timeline,
            telemetry=TokenUsageTelemetry(
                input_tokens=total_in,
                output_tokens=total_out,
                estimated_cost_usd=_estimate_cost_usd(total_in, total_out),
            ),
        )


class ReplayExtractionProvider:
    """Deterministic structured extraction provider for offline tests and local load testing."""

    async def extract_packet(
        self,
        pages: list[tuple[int, DocRole, bytes]],
        classifications: list[PageClassification],
    ) -> ExtractedPacket:
        bill_pages = [
            idx for idx, role, _ in pages if role in {"itemized_bill", "pharmacy_receipt"}
        ]
        discharge_pages = [idx for idx, role, _ in pages if role == "discharge_summary"]
        first_bill = bill_pages[0] if bill_pages else 0

        line_items = [
            BillLineItem(
                page_index=first_bill,
                line_index=1,
                raw_description="ICU Bed Charges (Day 1-3)",
                service_date="2026-11-10",
                category="icu_care",
                qty_raw="3",
                unit_rate_raw="5400.00",
                line_total_raw="16200.00",
                bbox=BoundingBox2D(ymin=190, xmin=60, ymax=230, xmax=930),
                confidence=0.96,
            ),
            BillLineItem(
                page_index=first_bill,
                line_index=2,
                raw_description="ICU Bed Charges (Post-Shift Day 4)",
                service_date="2026-11-13",
                category="icu_care",
                qty_raw="1",
                unit_rate_raw="5400.00",
                line_total_raw="5400.00",
                bbox=BoundingBox2D(ymin=240, xmin=60, ymax=280, xmax=930),
                confidence=0.95,
            ),
            BillLineItem(
                page_index=first_bill,
                line_index=3,
                raw_description="Complete Blood Count (CBC)",
                service_date="2026-11-11",
                category="diagnostic_lab",
                qty_raw="1",
                unit_rate_raw="350.00",
                line_total_raw="350.00",
                bbox=BoundingBox2D(ymin=300, xmin=60, ymax=340, xmax=930),
                confidence=0.97,
            ),
            BillLineItem(
                page_index=first_bill,
                line_index=4,
                raw_description="Hemoglobin (Hb) Estimation",
                service_date="2026-11-11",
                category="diagnostic_lab",
                qty_raw="1",
                unit_rate_raw="200.00",
                line_total_raw="200.00",
                bbox=BoundingBox2D(ymin=350, xmin=60, ymax=390, xmax=930),
                confidence=0.94,
            ),
            BillLineItem(
                page_index=first_bill,
                line_index=5,
                raw_description="CSSD Sterile Dressing Pack",
                service_date="2026-11-11",
                category="consumable",
                qty_raw="2",
                unit_rate_raw="450.00",
                line_total_raw="1200.00",
                bbox=BoundingBox2D(ymin=405, xmin=60, ymax=445, xmax=930),
                confidence=0.93,
            ),
            BillLineItem(
                page_index=first_bill,
                line_index=6,
                raw_description="DES Coronary Stent Xience",
                service_date="2026-11-11",
                category="implant_stent",
                qty_raw="1",
                unit_rate_raw="65000.00",
                line_total_raw="65000.00",
                bbox=BoundingBox2D(ymin=460, xmin=60, ymax=500, xmax=930),
                confidence=0.96,
            ),
        ]
        printed_totals = [
            PrintedTotals(
                page_index=first_bill,
                subtotal_raw="88350.00",
                grand_total_raw="88350.00",
                bbox=BoundingBox2D(ymin=820, xmin=520, ymax=870, xmax=930),
                confidence=0.96,
            )
        ]

        timeline = ClinicalTimeline()
        if discharge_pages:
            ds_page = discharge_pages[0]
            timeline = ClinicalTimeline(
                admission_ts="2026-11-10T09:30:00",
                icu_in_ts="2026-11-10T10:00:00",
                icu_out_ts="2026-11-12T16:00:00",
                ward_transfer_ts="2026-11-12T16:00:00",
                discharge_ts="2026-11-14T11:30:00",
                milestones=[
                    ClinicalMilestone(
                        milestone_type="ward_transfer",
                        timestamp_iso="2026-11-12T16:00:00",
                        ward_or_device="General Ward",
                        source_quote="Patient stabilized and shifted from ICU to General Ward on 12-Nov-2026 at 4:00 PM.",
                        page_index=ds_page,
                        bbox=BoundingBox2D(ymin=320, xmin=65, ymax=380, xmax=925),
                        confidence=0.95,
                    )
                ],
            )

        return ExtractedPacket(
            classifications=classifications,
            line_items=line_items,
            printed_totals=printed_totals,
            clinical_timeline=timeline,
            telemetry=TokenUsageTelemetry(
                input_tokens=3200, output_tokens=900, estimated_cost_usd="0.0032"
            ),
        )


def build_extraction_provider(settings: Settings | None = None) -> ExtractionProvider:
    cfg = settings or get_settings()
    if cfg.extraction_provider == "replay":
        if cfg.app_env == "production":
            raise ValueError("ReplayExtractionProvider cannot be used in production")
        return ReplayExtractionProvider()
    return GeminiExtractionClient(cfg)
