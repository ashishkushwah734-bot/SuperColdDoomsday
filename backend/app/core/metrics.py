from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from starlette.responses import Response

HTTP_REQUESTS_TOTAL = Counter(
    "medrecon_http_requests_total",
    "Total HTTP requests processed",
    ["method", "path_template", "status_code"],
)

HTTP_REQUEST_LATENCY_SECONDS = Histogram(
    "medrecon_http_request_latency_seconds",
    "HTTP request latency in seconds",
    ["method", "path_template"],
    buckets=(0.001, 0.002, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

PIPELINE_STAGE_LATENCY_SECONDS = Histogram(
    "medrecon_pipeline_stage_latency_seconds",
    "Worker pipeline stage latency in seconds",
    ["stage"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 15.0, 30.0, 60.0),
)

RATE_LIMIT_REJECTIONS_TOTAL = Counter(
    "medrecon_rate_limit_rejections_total",
    "Total requests rejected with HTTP 429",
    ["scope"],
)

DLQ_JOBS_TOTAL = Counter(
    "medrecon_dlq_jobs_total",
    "Total audit jobs sent to the dead-letter queue",
    ["stage"],
)

ACTIVE_SSE_STREAMS = Gauge(
    "medrecon_active_sse_streams",
    "Current active SSE connections",
)

QUEUE_DEPTH = Gauge(
    "medrecon_queue_depth",
    "Pending jobs per pipeline queue",
    ["queue"],
)


def metrics_response() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
