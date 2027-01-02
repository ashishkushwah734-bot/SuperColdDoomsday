"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  getAuditReport,
  getAuditStatus,
  purgeAuditJob,
  SessionExpiredError,
  subscribeAuditProgressStream,
  subscribeColdStartNotice,
} from "@/lib/apiClient";
import type { AuditReportResponse, AuditStatusResponse } from "@/types/audit";

interface UseAuditSessionResult {
  statusData: AuditStatusResponse | null;
  report: AuditReportResponse | null;
  loading: boolean;
  coldStartNotice: string | null;
  error: string | null;
  isExpired: boolean;
  purged: boolean;
  retry: () => void;
  purgeNow: () => Promise<void>;
}

export function useAuditSession(jobId: string): UseAuditSessionResult {
  const [statusData, setStatusData] = useState<AuditStatusResponse | null>(null);
  const [report, setReport] = useState<AuditReportResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [coldStartNotice, setColdStartNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isExpired, setIsExpired] = useState(false);
  const [purged, setPurged] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const activeRef = useRef(true);

  const retry = useCallback(() => {
    setError(null);
    setLoading(true);
    setAttempt((n) => n + 1);
  }, []);

  const purgeNow = useCallback(async () => {
    await purgeAuditJob(jobId);
    setPurged(true);
    setReport(null);
  }, [jobId]);

  useEffect(() => {
    return subscribeColdStartNotice(setColdStartNotice);
  }, []);

  useEffect(() => {
    activeRef.current = true;
    const controller = new AbortController();
    let pollTimer: ReturnType<typeof setTimeout> | null = null;
    let finished = false;

    async function fetchFinalReport() {
      const fullReport = await getAuditReport(jobId, controller.signal);
      if (!activeRef.current) return;
      finished = true;
      setReport(fullReport);
      setLoading(false);
    }

    async function pollOnce() {
      if (!activeRef.current || finished) return;
      try {
        const nextStatus = await getAuditStatus(jobId, controller.signal);
        if (!activeRef.current) return;
        setStatusData(nextStatus);
        setLoading(false);

        if (nextStatus.status === "completed") {
          await fetchFinalReport();
          return;
        }
        if (nextStatus.status === "failed") {
          finished = true;
          setError(
            nextStatus.error_message ||
              "We could not finish reading this scan. Please retake the unclear page and try again."
          );
          return;
        }
        pollTimer = setTimeout(() => {
          void pollOnce();
        }, 1500);
      } catch (err) {
        if (!activeRef.current || controller.signal.aborted) return;
        if (err instanceof SessionExpiredError) {
          finished = true;
          setIsExpired(true);
          setLoading(false);
          return;
        }
        setError(
          err instanceof Error
            ? err.message
            : "Connection paused briefly. Please tap retry to check again."
        );
        setLoading(false);
      }
    }

    async function startLiveUpdates() {
      // Initial status fetch ensures instant UI state even before the first SSE frame.
      await pollOnce();
      if (finished || !activeRef.current) return;

      try {
        await subscribeAuditProgressStream(
          jobId,
          (evt) => {
            if (!activeRef.current || finished) return;
            setStatusData((prev) => ({
              job_id: jobId,
              status: evt.status as AuditStatusResponse["status"],
              stage_label: evt.stage_label,
              progress_pct: evt.progress_pct,
              processed_pages: evt.processed_pages,
              total_pages: evt.total_pages,
              pages: prev?.pages || [],
              ttl_seconds_remaining: prev?.ttl_seconds_remaining ?? 86400,
              error_message: null,
            }));
            if (evt.status === "completed") {
              if (pollTimer) clearTimeout(pollTimer);
              void fetchFinalReport();
            } else if (evt.status === "failed") {
              if (pollTimer) clearTimeout(pollTimer);
              void pollOnce();
            }
          },
          controller.signal
        );
      } catch {
        // Polling fallback continues transparently if SSE drops on weak mobile networks.
      }
    }

    void startLiveUpdates();

    return () => {
      activeRef.current = false;
      controller.abort();
      if (pollTimer) clearTimeout(pollTimer);
    };
  }, [jobId, attempt]);

  return {
    statusData,
    report,
    loading,
    coldStartNotice,
    error,
    isExpired,
    purged,
    retry,
    purgeNow,
  };
}
