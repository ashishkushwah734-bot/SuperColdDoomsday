import io
import json
import time
import uuid

from locust import HttpUser, between, task
from PIL import Image, ImageDraw


def _make_sample_jpeg() -> bytes:
    img = Image.new("RGB", (480, 640), (240, 240, 240))
    draw = ImageDraw.Draw(img)
    draw.text((24, 80), "ICU Bed 5400", fill=(20, 20, 20))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


SAMPLE_JPEG = _make_sample_jpeg()


class CaregiverAuditUser(HttpUser):
    wait_time = between(0.2, 0.8)

    def on_start(self) -> None:
        resp = self.client.post("/api/v1/auth/guest", name="/api/v1/auth/guest")
        if resp.status_code == 201:
            self.token = resp.json()["access_token"]
        else:
            self.token = ""

    @task(2)
    def health_check(self) -> None:
        self.client.get("/health/live", name="/health/live")

    @task(3)
    def submit_poll_and_fetch_report(self) -> None:
        if not self.token:
            return
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Idempotency-Key": uuid.uuid4().hex,
        }
        upload = self.client.post(
            "/api/v1/audits",
            name="/api/v1/audits",
            headers=headers,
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
            files=[("files", ("bill.jpg", SAMPLE_JPEG, "image/jpeg"))],
        )
        if upload.status_code == 429:
            return
        if upload.status_code != 202:
            return

        job_id = upload.json()["job_id"]
        auth_headers = {"Authorization": f"Bearer {self.token}"}

        for _ in range(15):
            st = self.client.get(
                f"/api/v1/audits/{job_id}/status",
                name="/api/v1/audits/[id]/status",
                headers=auth_headers,
            )
            if st.status_code == 200 and st.json().get("status") == "completed":
                break
            time.sleep(0.1)

        self.client.get(
            f"/api/v1/audits/{job_id}/report",
            name="/api/v1/audits/[id]/report",
            headers=auth_headers,
        )
        self.client.delete(
            f"/api/v1/audits/{job_id}",
            name="/api/v1/audits/[id]",
            headers=auth_headers,
        )
