import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  stages: [
    { duration: "15s", target: 50 },
    { duration: "30s", target: 200 },
    { duration: "15s", target: 0 },
  ],
  thresholds: {
    http_req_failed: ["rate<0.02"],
    http_req_duration: ["p(95)<500"],
  },
};

const BASE_URL = __ENV.BASE_URL || "http://127.0.0.1:8000";

export default function () {
  const health = http.get(`${BASE_URL}/health/live`);
  check(health, { "health live is 200": (r) => r.status === 200 });

  const guest = http.post(`${BASE_URL}/api/v1/auth/guest`);
  check(guest, { "guest auth 201 or 429": (r) => r.status === 201 || r.status === 429 });

  if (guest.status === 201) {
    const token = guest.json("access_token");
    const me = http.get(`${BASE_URL}/api/v1/auth/me`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    check(me, { "me 200": (r) => r.status === 200 });
  }
  sleep(0.3);
}
