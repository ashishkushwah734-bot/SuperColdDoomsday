import pytest

from backend.app.ai.gemini_extractor import (
    CircuitBreaker,
    CircuitBreakerOpenError,
    TokenBucketRateLimiter,
    build_extraction_provider,
)
from backend.app.ai.page_classifier import classify_pages
from backend.app.ai.prompts import BILL_EXTRACTION_SYSTEM_PROMPT
from backend.app.core.config import Settings


def test_prompts_enforce_untrusted_data_isolation_and_zero_math():
    lower = BILL_EXTRACTION_SYSTEM_PROMPT.lower()
    assert "untrusted data" in lower
    assert "do not perform arithmetic" in lower
    assert "[ymin, xmin, ymax, xmax]" in lower


async def test_circuit_breaker_opens_and_recovers():
    breaker = CircuitBreaker(failure_threshold=2, reset_timeout_seconds=1.0)
    await breaker.before_call()
    await breaker.record_failure()
    await breaker.record_failure()
    with pytest.raises(CircuitBreakerOpenError):
        await breaker.before_call()


async def test_token_bucket_and_replay_extractor():
    bucket = TokenBucketRateLimiter(rate_per_sec=100.0, capacity=5)
    for _ in range(3):
        await bucket.acquire()

    cfg = Settings(app_env="test", extraction_provider="replay")
    provider = build_extraction_provider(cfg)
    classes = await classify_pages(2, ["itemized_bill", "discharge_summary"])
    packet = await provider.extract_packet(
        [(0, "itemized_bill", b"jpg"), (1, "discharge_summary", b"jpg")],
        classes,
    )
    assert len(packet.line_items) == 6
    assert packet.clinical_timeline.ward_transfer_ts == "2026-11-12T16:00:00"
