import json
import time

from backend.tests.conftest import make_synthetic_bill_jpeg
from fastapi.testclient import TestClient


def test_full_audit_lifecycle_idempotency_sse_ownership_and_purge(test_app):
    bill_img = make_synthetic_bill_jpeg()

    with TestClient(test_app) as client:
        live = client.get("/health/live")
        assert live.status_code == 200
        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json()["nppa_items"] >= 10

        user_a = client.post("/api/v1/auth/guest").json()["access_token"]
        user_b = client.post("/api/v1/auth/guest").json()["access_token"]

        missing_consent = client.post(
            "/api/v1/audits",
            headers={"Authorization": f"Bearer {user_a}"},
            data={"dpdp_consent_accepted": "false"},
            files=[("files", ("bill.jpg", bill_img, "image/jpeg"))],
        )
        assert missing_consent.status_code == 400

        idem_headers = {"Authorization": f"Bearer {user_a}", "Idempotency-Key": "mobile-retry-1"}
        created_1 = client.post(
            "/api/v1/audits",
            headers=idem_headers,
            data={
                "dpdp_consent_accepted": "true",
                "page_roles_json": json.dumps(["itemized_bill"]),
                "facility_context_json": json.dumps(
                    {"city_tier": "Y", "is_nabh": False, "ward_category": "semi_private"}
                ),
            },
            files=[("files", ("bill.jpg", bill_img, "image/jpeg"))],
        )
        assert created_1.status_code == 202
        job_id = created_1.json()["job_id"]

        created_2 = client.post(
            "/api/v1/audits",
            headers=idem_headers,
            data={
                "dpdp_consent_accepted": "true",
                "page_roles_json": json.dumps(["itemized_bill"]),
            },
            files=[("files", ("bill.jpg", bill_img, "image/jpeg"))],
        )
        assert created_2.status_code == 202
        assert created_2.json()["job_id"] == job_id

        # Poll until async worker finishes.
        status_payload = {}
        for _ in range(40):
            status_resp = client.get(
                f"/api/v1/audits/{job_id}/status",
                headers={"Authorization": f"Bearer {user_a}"},
            )
            assert status_resp.status_code == 200
            status_payload = status_resp.json()
            if status_payload["status"] == "completed":
                break
            time.sleep(0.08)
        assert status_payload["status"] == "completed"

        # SSE stream returns immediate terminal snapshot cleanly.
        with client.stream(
            "GET",
            f"/api/v1/audits/{job_id}/events",
            headers={"Authorization": f"Bearer {user_a}"},
        ) as sse:
            assert sse.status_code == 200
            lines = [line for line in sse.iter_lines() if line.startswith("data:")]
            assert lines and json.loads(lines[-1].removeprefix("data: "))["status"] == "completed"

        # Cross-user access must return 403 Forbidden.
        forbidden = client.get(
            f"/api/v1/audits/{job_id}/report",
            headers={"Authorization": f"Bearer {user_b}"},
        )
        assert forbidden.status_code == 403

        report = client.get(
            f"/api/v1/audits/{job_id}/report",
            headers={"Authorization": f"Bearer {user_a}"},
        )
        assert report.status_code == 200
        assert len(report.json()["findings"]) == 3

        qsheet = client.get(
            f"/api/v1/audits/{job_id}/question-sheet",
            headers={"Authorization": f"Bearer {user_a}"},
        )
        assert qsheet.status_code == 200
        assert len(qsheet.json()["top_questions"]) == 3

        crop = client.get(
            f"/api/v1/audits/{job_id}/pages/0/image?crop=190,60,230,930",
            headers={"Authorization": f"Bearer {user_a}"},
        )
        assert crop.status_code == 200
        assert crop.headers["content-type"] == "image/jpeg"

        proof_url = client.get(
            f"/api/v1/audits/{job_id}/pages/0/proof-url?crop=190,60,230,930",
            headers={"Authorization": f"Bearer {user_a}"},
        )
        assert proof_url.status_code == 200
        assert proof_url.json() == {"url": None, "expires_in": 0}

        metrics = client.get("/metrics")
        assert metrics.status_code == 200
        assert "medrecon_http_requests_total" in metrics.text

        purged = client.delete(
            f"/api/v1/audits/{job_id}",
            headers={"Authorization": f"Bearer {user_a}"},
        )
        assert purged.status_code == 200

        after_purge = client.get(
            f"/api/v1/audits/{job_id}/report",
            headers={"Authorization": f"Bearer {user_a}"},
        )
        assert after_purge.status_code == 410
