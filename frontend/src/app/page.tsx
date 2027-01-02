"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ChevronDown, ChevronUp, Loader2 } from "lucide-react";

import { CaptureUploader } from "@/components/CaptureUploader";
import { ConsentBanner } from "@/components/ConsentBanner";
import {
  createAuditJob,
  subscribeColdStartNotice,
  warmUpAuditServer,
} from "@/lib/apiClient";
import type { CityTier, DocRole, FacilityContext, QueuedPage, WardCategory } from "@/types/audit";

export default function HomePage() {
  const router = useRouter();
  const [consentAccepted, setConsentAccepted] = useState(false);
  const [pages, setPages] = useState<QueuedPage[]>([]);
  const [showHospitalOptions, setShowHospitalOptions] = useState(false);
  const [facilityContext, setFacilityContext] = useState<FacilityContext>({
    city_tier: "Y",
    is_nabh: false,
    ward_category: "semi_private",
  });
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [coldStartNotice, setColdStartNotice] = useState<string | null>(null);
  const idempotencyKeyRef = useRef<string>("");

  const pagesRef = useRef<QueuedPage[]>([]);
  useEffect(() => {
    pagesRef.current = pages;
  }, [pages]);

  useEffect(() => {
    warmUpAuditServer();
    return subscribeColdStartNotice(setColdStartNotice);
  }, []);

  useEffect(() => {
    return () => {
      for (const page of pagesRef.current) {
        if (page.previewUrl) URL.revokeObjectURL(page.previewUrl);
      }
    };
  }, []);

  function handleAddPages(items: QueuedPage[]) {
    idempotencyKeyRef.current = "";
    setSubmitError(null);
    setPages((prev) => [...prev, ...items]);
  }

  function handleRemovePage(id: string) {
    idempotencyKeyRef.current = "";
    setPages((prev) => {
      const target = prev.find((p) => p.id === id);
      if (target?.previewUrl) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((p) => p.id !== id);
    });
  }

  function handleMovePage(id: string, direction: "left" | "right") {
    idempotencyKeyRef.current = "";
    setPages((prev) => {
      const idx = prev.findIndex((p) => p.id === id);
      if (idx === -1) return prev;
      const swapIdx = direction === "left" ? idx - 1 : idx + 1;
      if (swapIdx < 0 || swapIdx >= prev.length) return prev;
      const copy = [...prev];
      const current = copy[idx];
      const target = copy[swapIdx];
      if (!current || !target) return prev;
      copy[idx] = target;
      copy[swapIdx] = current;
      return copy;
    });
  }

  function handleUpdateRole(id: string, role: Exclude<DocRole, "unreadable">) {
    setPages((prev) => prev.map((p) => (p.id === id ? { ...p, docRole: role } : p)));
  }

  async function handleSubmit() {
    if (!consentAccepted || pages.length === 0 || submitting) return;
    setSubmitting(true);
    setSubmitError(null);
    if (!idempotencyKeyRef.current) {
      idempotencyKeyRef.current =
        typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
          ? crypto.randomUUID()
          : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
    }

    try {
      const created = await createAuditJob({
        files: pages.map((p) => ({ file: p.file, docRole: p.docRole })),
        consentAccepted,
        facilityContext,
        idempotencyKey: idempotencyKeyRef.current,
      });
      router.push(`/audit/${created.job_id}`);
    } catch (err) {
      setSubmitError(
        err instanceof Error
          ? err.message
          : "Something interrupted the upload. Your pages are still saved here—please tap retry."
      );
      setSubmitting(false);
    }
  }

  const canSubmit = consentAccepted && pages.length > 0 && !submitting;

  return (
    <div className="space-y-5">
      <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm">
        <div className="flex flex-wrap items-center gap-2 text-xs font-medium text-teal-800">
          <span className="rounded-full bg-teal-50 px-2.5 py-1 border border-teal-200">
            1. Scan or Upload
          </span>
          <span className="text-slate-400">-&gt;</span>
          <span className="rounded-full bg-slate-100 px-2.5 py-1 text-slate-600">
            2. Automatic Check
          </span>
          <span className="text-slate-400">-&gt;</span>
          <span className="rounded-full bg-slate-100 px-2.5 py-1 text-slate-600">
            3. Question Sheet
          </span>
        </div>

        <h1 className="mt-3 text-xl sm:text-2xl font-bold tracking-tight text-slate-900">
          Check your hospital bill calmly before paying at the counter
        </h1>
        <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
          Snap photos of your itemized bill and discharge summary. In about a minute, get a short,
          polite list of questions to confirm totals, dates, and government medicine caps.
        </p>
      </section>

      <ConsentBanner accepted={consentAccepted} onToggle={setConsentAccepted} />

      <CaptureUploader
        pages={pages}
        disabled={!consentAccepted}
        onAddPages={handleAddPages}
        onRemovePage={handleRemovePage}
        onMovePage={handleMovePage}
        onUpdateRole={handleUpdateRole}
      />

      <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
        <button
          type="button"
          onClick={() => setShowHospitalOptions((v) => !v)}
          className="flex min-h-[48px] w-full items-center justify-between px-4 py-3 text-left text-sm font-medium text-slate-800 hover:bg-slate-50 rounded-xl"
        >
          <span>Optional: Hospital city &amp; room details (improves reference rates)</span>
          {showHospitalOptions ? (
            <ChevronUp className="h-4 w-4 text-slate-500" />
          ) : (
            <ChevronDown className="h-4 w-4 text-slate-500" />
          )}
        </button>

        {showHospitalOptions && (
          <div className="grid grid-cols-1 gap-4 border-t border-slate-200 p-4 sm:grid-cols-3">
            <label className="block text-xs font-medium text-slate-700">
              City Size
              <select
                value={facilityContext.city_tier}
                onChange={(e) =>
                  setFacilityContext((prev) => ({
                    ...prev,
                    city_tier: e.target.value as CityTier,
                  }))
                }
                className="mt-1.5 min-h-[44px] w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900"
              >
                <option value="X">Metro (Tier X)</option>
                <option value="Y">Mid-Size City (Tier Y)</option>
                <option value="Z">Smaller Town (Tier Z)</option>
              </select>
            </label>

            <label className="block text-xs font-medium text-slate-700">
              Room Category
              <select
                value={facilityContext.ward_category}
                onChange={(e) =>
                  setFacilityContext((prev) => ({
                    ...prev,
                    ward_category: e.target.value as WardCategory,
                  }))
                }
                className="mt-1.5 min-h-[44px] w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900"
              >
                <option value="general">General Ward</option>
                <option value="semi_private">Semi-Private Room</option>
                <option value="private">Private Room</option>
              </select>
            </label>

            <label className="flex min-h-[44px] items-center gap-2.5 self-end rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-800 cursor-pointer">
              <input
                type="checkbox"
                checked={facilityContext.is_nabh}
                onChange={(e) =>
                  setFacilityContext((prev) => ({ ...prev, is_nabh: e.target.checked }))
                }
                className="h-4 w-4 rounded border-slate-300 text-brand focus:ring-brand"
              />
              NABH Accredited Hospital
            </label>
          </div>
        )}
      </section>

      {coldStartNotice && (
        <div
          role="status"
          aria-live="polite"
          className="flex items-center gap-2.5 rounded-xl border border-teal-200 bg-teal-50 p-4 text-sm text-teal-900"
        >
          <Loader2 className="h-4 w-4 shrink-0 animate-spin text-teal-700" aria-hidden="true" />
          <span>{coldStartNotice}</span>
        </div>
      )}

      {submitError && !coldStartNotice && (
        <div
          role="alert"
          className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950"
        >
          {submitError}
        </div>
      )}

      <div className="fixed bottom-0 left-0 right-0 z-20 border-t border-slate-200 bg-white/95 p-3 backdrop-blur sm:static sm:border-none sm:bg-transparent sm:p-0">
        <div className="mx-auto max-w-4xl flex items-center justify-end gap-3">
          <button
            type="button"
            disabled={!canSubmit}
            onClick={() => void handleSubmit()}
            className="inline-flex min-h-[50px] w-full sm:w-auto items-center justify-center gap-2 rounded-xl bg-brand px-7 py-3 text-base font-semibold text-white shadow-sm hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-45"
          >
            {submitting && <Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" />}
            {submitting
              ? "Uploading securely..."
              : submitError
                ? "Retry Checking My Bill"
                : `Check My Bill (${pages.length} ${pages.length === 1 ? "page" : "pages"})`}
          </button>
        </div>
      </div>
    </div>
  );
}
