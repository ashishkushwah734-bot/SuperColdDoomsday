import json
import logging
import re
import time
import uuid

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

_PHONE_PATTERN = re.compile(r"(?:\+91[\-\s]?)?[6-9]\d{9}\b")
_AADHAAR_PATTERN = re.compile(r"\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b")
_EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_BEARER_PATTERN = re.compile(r"Bearer\s+[A-Za-z0-9\-_\.]+", re.IGNORECASE)

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(self), microphone=(), geolocation=()",
    "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
    "Content-Security-Policy": (
        "default-src 'self'; "
        "img-src 'self' data: blob:; "
        "style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; "
        "connect-src 'self'; "
        "frame-ancestors 'none'"
    ),
}

logger = logging.getLogger("medrecon.access")


def scrub_pii(value: str) -> str:
    redacted = _BEARER_PATTERN.sub("Bearer [REDACTED]", value)
    redacted = _EMAIL_PATTERN.sub("[EMAIL]", redacted)
    redacted = _AADHAAR_PATTERN.sub("[ID_REDACTED]", redacted)
    redacted = _PHONE_PATTERN.sub("[PHONE]", redacted)
    return redacted


class RequestContextAndSecurityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        request.state.request_id = request_id
        started = time.perf_counter()

        response = await call_next(request)

        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        response.headers["X-Request-ID"] = request_id
        for header_name, header_val in _SECURITY_HEADERS.items():
            response.headers.setdefault(header_name, header_val)

        if logger.isEnabledFor(logging.INFO) and not request.url.path.startswith("/health"):
            log_record = {
                "event": "http_request",
                "request_id": request_id,
                "method": request.method,
                "path": scrub_pii(request.url.path),
                "status_code": response.status_code,
                "latency_ms": elapsed_ms,
                "user_id": getattr(request.state, "user_id", None),
            }
            logger.info(json.dumps(log_record, separators=(",", ":")))

        return response
