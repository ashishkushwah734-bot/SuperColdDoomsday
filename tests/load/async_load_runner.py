import argparse
import asyncio
import io
import json
import math
import time
import uuid
from collections import Counter

import httpx
from PIL import Image, ImageDraw


def _make_sample_jpeg() -> bytes:
    img = Image.new("RGB", (480, 640), (240, 240, 240))
    draw = ImageDraw.Draw(img)
    draw.text((24, 80), "ICU Bed 5400", fill=(20, 20, 20))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(
        len(sorted_vals) - 1, max(0, math.ceil((pct / 100.0) * len(sorted_vals)) - 1)
    )
    return round(sorted_vals[idx], 2)


async def _virtual_user(
    client: httpx.AsyncClient,
    sample_jpeg: bytes,
    stop_at: float,
    latencies: dict[str, list[float]],
    statuses: Counter[str],
    errors: list[str],
    completed: list[int],
) -> None:
    resp = await client.post("/api/v1/auth/guest")
    statuses[f"POST /auth/guest:{resp.status_code}"] += 1
    if resp.status_code != 201:
        errors.append(f"POST /auth/guest -> {resp.status_code}")
        return
    token = resp.json()["access_token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    while time.monotonic() < stop_at:
        t0 = time.perf_counter()
        health = await client.get("/health/live")
        latencies["GET /health/live"].append((time.perf_counter() - t0) * 1000.0)
        statuses[f"GET /health/live:{health.status_code}"] += 1
        if health.status_code >= 500:
            errors.append(f"/health/live -> {health.status_code}")

        t1 = time.perf_counter()
        up = await client.post(
            "/api/v1/audits",
            headers={**auth_headers, "Idempotency-Key": uuid.uuid4().hex},
            data={
                "dpdp_consent_accepted": "true",
                "page_roles_json": json.dumps(["itemized_bill"]),
                "facility_context_json": json.dumps(
                    {
                        "city_tier": "Y",
                        "is_nabh": False,
                        "ward_category": "semi_private",
                    }
                ),
            },
            files=[("files", ("bill.jpg", sample_jpeg, "image/jpeg"))],
        )
        latencies["POST /audits"].append((time.perf_counter() - t1) * 1000.0)
        statuses[f"POST /audits:{up.status_code}"] += 1
        if up.status_code >= 500:
            errors.append(f"POST /audits -> {up.status_code}")
        if up.status_code != 202:
            await asyncio.sleep(0.1)
            continue

        job_id = up.json()["job_id"]
        for _ in range(30):
            ts = time.perf_counter()
            st = await client.get(
                f"/api/v1/audits/{job_id}/status", headers=auth_headers
            )
            latencies["GET /audits/status"].append((time.perf_counter() - ts) * 1000.0)
            statuses[f"GET /audits/status:{st.status_code}"] += 1
            if st.status_code == 200 and st.json().get("status") == "completed":
                break
            await asyncio.sleep(0.08)

        tr = time.perf_counter()
        rep = await client.get(f"/api/v1/audits/{job_id}/report", headers=auth_headers)
        latencies["GET /audits/report"].append((time.perf_counter() - tr) * 1000.0)
        statuses[f"GET /audits/report:{rep.status_code}"] += 1
        if rep.status_code >= 500:
            errors.append(f"GET /report -> {rep.status_code}")

        td = time.perf_counter()
        dl = await client.delete(f"/api/v1/audits/{job_id}", headers=auth_headers)
        latencies["DELETE /audits"].append((time.perf_counter() - td) * 1000.0)
        statuses[f"DELETE /audits:{dl.status_code}"] += 1
        if rep.status_code == 200 and dl.status_code == 200:
            completed[0] += 1

        await asyncio.sleep(0.15)


async def run_load(base_url: str, users: int, duration_seconds: float) -> dict:
    sample_jpeg = _make_sample_jpeg()
    latencies: dict[str, list[float]] = {
        "GET /health/live": [],
        "POST /audits": [],
        "GET /audits/status": [],
        "GET /audits/report": [],
        "DELETE /audits": [],
    }
    statuses: Counter[str] = Counter()
    errors: list[str] = []
    completed = [0]

    limits = httpx.Limits(max_connections=users * 2, max_keepalive_connections=users)
    started = time.perf_counter()
    stop_at = time.monotonic() + duration_seconds

    async with httpx.AsyncClient(
        base_url=base_url,
        timeout=30.0,
        limits=limits,
        trust_env=False,
    ) as client:
        tasks = [
            asyncio.create_task(
                _virtual_user(
                    client, sample_jpeg, stop_at, latencies, statuses, errors, completed
                )
            )
            for _ in range(users)
        ]
        await asyncio.gather(*tasks)

    elapsed = round(time.perf_counter() - started, 2)
    total_requests = sum(statuses.values())
    endpoints = {}
    for name, vals in latencies.items():
        s = sorted(vals)
        endpoints[name] = {
            "count": len(s),
            "p50_ms": _percentile(s, 50),
            "p95_ms": _percentile(s, 95),
            "p99_ms": _percentile(s, 99),
        }

    return {
        "concurrent_users": users,
        "duration_seconds": elapsed,
        "total_requests": total_requests,
        "completed_audits": completed[0],
        "rps": round(total_requests / max(0.1, elapsed), 2),
        "server_errors": len(errors),
        "status_counts": dict(sorted(statuses.items())),
        "endpoints": endpoints,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run async concurrent load test")
    parser.add_argument("--host", default="http://127.0.0.1:8765")
    parser.add_argument("--users", type=int, default=50)
    parser.add_argument("--duration", type=float, default=15.0)
    args = parser.parse_args()

    result = asyncio.run(run_load(args.host, args.users, args.duration))
    print(json.dumps(result, indent=2))
    return 1 if (result["server_errors"] > 0 or result["completed_audits"] == 0) else 0


if __name__ == "__main__":
    raise SystemExit(main())
