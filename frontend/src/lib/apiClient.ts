import type {
  AuditJobCreated,
  AuditReportResponse,
  AuditStatusResponse,
  DocRole,
  FacilityContext,
} from "@/types/audit";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "/api/v1";
const API_ORIGIN = API_BASE.replace(/\/api\/v1\/?$/, "");
const TOKEN_KEY = "medrecon_access_token";
const COLD_START_MESSAGE =
  "Starting secure audit server, this takes a few seconds on first visit...";
const TRANSIENT_STATUSES = new Set([502, 503, 504]);

type ColdStartListener = (message: string | null) => void;
const coldStartListeners = new Set<ColdStartListener>();
let activeSlowRequests = 0;

function emitColdStartMessage(message: string | null): void {
  for (const listener of coldStartListeners) {
    listener(message);
  }
}

export function subscribeColdStartNotice(listener: ColdStartListener): () => void {
  coldStartListeners.add(listener);
  return () => {
    coldStartListeners.delete(listener);
  };
}

export function warmUpAuditServer(): void {
  if (typeof window === "undefined") return;
  const healthUrl = `${API_ORIGIN}/health/live`;
  void fetch(healthUrl, { method: "GET", mode: "cors", cache: "no-store" }).catch(() => {
    // Silent non-blocking wake-up ping.
  });
}

function sleepWithAbort(ms: number, signal?: AbortSignal | null): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(new DOMException("Aborted", "AbortError"));
      return;
    }
    const timer = setTimeout(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    const onAbort = () => {
      clearTimeout(timer);
      reject(new DOMException("Aborted", "AbortError"));
    };
    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

export async function fetchWithColdStartRetry(
  url: string,
  init: RequestInit = {},
  options?: { slowThresholdMs?: number; maxRetries?: number; retryDelayMs?: number }
): Promise<Response> {
  const slowMs = options?.slowThresholdMs ?? 5000;
  const maxRetries = options?.maxRetries ?? 2;
  const retryDelayMs = options?.retryDelayMs ?? 2000;
  let markedSlow = false;

  const markSlow = () => {
    if (!markedSlow) {
      markedSlow = true;
      activeSlowRequests += 1;
      emitColdStartMessage(COLD_START_MESSAGE);
    }
  };

  const timer = setTimeout(markSlow, slowMs);
  try {
    for (let attempt = 0; attempt <= maxRetries; attempt += 1) {
      try {
        const resp = await fetch(url, init);
        if (TRANSIENT_STATUSES.has(resp.status) && attempt < maxRetries) {
          markSlow();
          await sleepWithAbort(retryDelayMs * (attempt + 1), init.signal);
          continue;
        }
        return resp;
      } catch (err) {
        if (init.signal?.aborted || (err instanceof Error && err.name === "AbortError")) {
          throw err;
        }
        if (attempt >= maxRetries) {
          throw err;
        }
        markSlow();
        await sleepWithAbort(retryDelayMs * (attempt + 1), init.signal);
      }
    }
    return await fetch(url, init);
  } finally {
    clearTimeout(timer);
    if (markedSlow) {
      activeSlowRequests = Math.max(0, activeSlowRequests - 1);
      if (activeSlowRequests === 0) {
        emitColdStartMessage(null);
      }
    }
  }
}

export class SessionExpiredError extends Error {
  constructor(message = "This scan was automatically deleted for your privacy.") {
    super(message);
    this.name = "SessionExpiredError";
  }
}

export class ApiRequestError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
  }
}

export function getStoredAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.sessionStorage.getItem(TOKEN_KEY);
}

export function setStoredAccessToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.sessionStorage.setItem(TOKEN_KEY, token);
  } else {
    window.sessionStorage.removeItem(TOKEN_KEY);
  }
}

export async function ensureAuthToken(): Promise<string> {
  const existing = getStoredAccessToken();
  if (existing) return existing;

  const refreshResp = await fetchWithColdStartRetry(`${API_BASE}/auth/refresh`, {
    method: "POST",
    credentials: "include",
  });
  if (refreshResp.ok) {
    const data = (await refreshResp.json()) as { access_token: string };
    setStoredAccessToken(data.access_token);
    return data.access_token;
  }

  const guestResp = await fetchWithColdStartRetry(`${API_BASE}/auth/guest`, {
    method: "POST",
    credentials: "include",
  });
  if (!guestResp.ok) {
    throw new ApiRequestError(
      guestResp.status,
      "Unable to start a private session right now. Please try again."
    );
  }
  const guestData = (await guestResp.json()) as { access_token: string };
  setStoredAccessToken(guestData.access_token);
  return guestData.access_token;
}

async function authorizedFetch(path: string, init: RequestInit = {}): Promise<Response> {
  let token = await ensureAuthToken();
  const makeHeaders = (bearer: string) => {
    const hdrs = new Headers(init.headers || {});
    hdrs.set("Authorization", `Bearer ${bearer}`);
    return hdrs;
  };

  let resp = await fetchWithColdStartRetry(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
    headers: makeHeaders(token),
  });

  if (resp.status === 401) {
    setStoredAccessToken(null);
    token = await ensureAuthToken();
    resp = await fetchWithColdStartRetry(`${API_BASE}${path}`, {
      ...init,
      credentials: "include",
      headers: makeHeaders(token),
    });
  }

  if (resp.status === 404 || resp.status === 410) {
    throw new SessionExpiredError();
  }
  return resp;
}

function friendlyErrorMessage(status: number, fallback: string): string {
  if (status === 429) {
    return "You are uploading quickly. Please wait a few seconds and try again.";
  }
  if (status === 413) {
    return "One of the photos is too large. Please retake it at a lower resolution.";
  }
  if (status >= 500) {
    return "Our servers are busy right now. Your photos are still safe here—please tap retry.";
  }
  return fallback;
}

export async function createAuditJob(params: {
  files: { file: File; docRole: Exclude<DocRole, "unreadable"> }[];
  consentAccepted: boolean;
  facilityContext: FacilityContext;
  idempotencyKey: string;
}): Promise<AuditJobCreated> {
  const form = new FormData();
  const roles: string[] = [];
  for (const entry of params.files) {
    form.append("files", entry.file, entry.file.name);
    roles.push(entry.docRole);
  }
  form.append("dpdp_consent_accepted", String(params.consentAccepted));
  form.append("page_roles_json", JSON.stringify(roles));
  form.append("facility_context_json", JSON.stringify(params.facilityContext));

  const resp = await authorizedFetch("/audits", {
    method: "POST",
    body: form,
    headers: {
      "Idempotency-Key": params.idempotencyKey,
    },
  });

  if (!resp.ok) {
    let detail = "Could not upload your bill pages. Please check your connection and try again.";
    try {
      const body = (await resp.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // Ignore non-JSON error bodies.
    }
    throw new ApiRequestError(resp.status, friendlyErrorMessage(resp.status, detail));
  }

  return (await resp.json()) as AuditJobCreated;
}

export async function getAuditStatus(
  jobId: string,
  signal?: AbortSignal
): Promise<AuditStatusResponse> {
  const resp = await authorizedFetch(`/audits/${encodeURIComponent(jobId)}/status`, {
    method: "GET",
    signal,
  });
  if (!resp.ok) {
    throw new ApiRequestError(
      resp.status,
      friendlyErrorMessage(resp.status, "Unable to check your scan progress right now.")
    );
  }
  return (await resp.json()) as AuditStatusResponse;
}

export async function getAuditReport(
  jobId: string,
  signal?: AbortSignal
): Promise<AuditReportResponse> {
  const resp = await authorizedFetch(`/audits/${encodeURIComponent(jobId)}/report`, {
    method: "GET",
    signal,
  });
  if (!resp.ok) {
    throw new ApiRequestError(
      resp.status,
      friendlyErrorMessage(resp.status, "Your summary is still finishing. Please wait a moment.")
    );
  }
  return (await resp.json()) as AuditReportResponse;
}

export async function fetchPageImageBlobUrl(
  jobId: string,
  pageIndex: number,
  crop?: { ymin: number; xmin: number; ymax: number; xmax: number },
  signal?: AbortSignal
): Promise<string> {
  if (crop) {
    try {
      const presignedResp = await authorizedFetch(
        `/audits/${encodeURIComponent(jobId)}/pages/${pageIndex}/proof-url?crop=${crop.ymin},${crop.xmin},${crop.ymax},${crop.xmax}`,
        { method: "GET", signal }
      );
      if (presignedResp.ok) {
        const data = (await presignedResp.json()) as { url?: string | null };
        if (data.url) {
          return data.url;
        }
      }
    } catch {
      // Fall back cleanly to authenticated backend image streaming.
    }
  }

  const query = crop
    ? `?crop=${crop.ymin},${crop.xmin},${crop.ymax},${crop.xmax}`
    : "";
  const resp = await authorizedFetch(
    `/audits/${encodeURIComponent(jobId)}/pages/${pageIndex}/image${query}`,
    { method: "GET", signal }
  );
  if (!resp.ok) {
    throw new ApiRequestError(resp.status, "Could not load the bill image preview.");
  }
  const blob = await resp.blob();
  return URL.createObjectURL(blob);
}

export async function purgeAuditJob(jobId: string): Promise<void> {
  const resp = await authorizedFetch(`/audits/${encodeURIComponent(jobId)}`, {
    method: "DELETE",
  });
  if (!resp.ok && resp.status !== 404 && resp.status !== 410) {
    throw new ApiRequestError(
      resp.status,
      friendlyErrorMessage(resp.status, "Could not delete the scan immediately.")
    );
  }
}

export async function subscribeAuditProgressStream(
  jobId: string,
  onEvent: (data: {
    status: string;
    stage_label: string;
    progress_pct: number;
    processed_pages: number;
    total_pages: number;
  }) => void,
  signal: AbortSignal
): Promise<void> {
  const token = await ensureAuthToken();
  const resp = await fetch(`${API_BASE}/audits/${encodeURIComponent(jobId)}/events`, {
    method: "GET",
    credentials: "include",
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: "text/event-stream",
    },
    signal,
  });

  if (resp.status === 404 || resp.status === 410) {
    throw new SessionExpiredError();
  }
  if (!resp.ok || !resp.body) {
    throw new ApiRequestError(resp.status, "Live updates paused; switching to standard check.");
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split("\n\n");
    buffer = chunks.pop() || "";

    for (const chunk of chunks) {
      for (const line of chunk.split("\n")) {
        if (line.startsWith("data:")) {
          const jsonText = line.slice(5).trim();
          if (jsonText) {
            onEvent(JSON.parse(jsonText));
          }
        }
      }
    }
  }
}
