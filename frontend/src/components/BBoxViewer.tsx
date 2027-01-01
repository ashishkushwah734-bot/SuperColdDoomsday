"use client";

import { useEffect, useState } from "react";
import { Maximize2, Minimize2, ZoomIn } from "lucide-react";

import { fetchPageImageBlobUrl } from "@/lib/apiClient";
import type { EvidenceRef } from "@/types/audit";

interface BBoxViewerProps {
  jobId: string;
  evidenceList: EvidenceRef[];
  title?: string;
}

function clampPct(val: number): number {
  return Math.max(0, Math.min(100, val));
}

export function BBoxViewer({ jobId, evidenceList, title }: BBoxViewerProps) {
  const [activeIdx, setActiveIdx] = useState(0);
  const [zoomedCrop, setZoomedCrop] = useState(false);
  const [imageUrl, setImageUrl] = useState<string | null>(null);
  const [loadingImg, setLoadingImg] = useState(false);
  const [imgError, setImgError] = useState<string | null>(null);

  const active = evidenceList[activeIdx] ?? evidenceList[0];

  useEffect(() => {
    setActiveIdx(0);
  }, [evidenceList]);

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    let createdUrl: string | null = null;
    setLoadingImg(true);
    setImgError(null);

    fetchPageImageBlobUrl(
      jobId,
      active.page_index,
      zoomedCrop ? active.bbox : undefined,
      controller.signal
    )
      .then((url) => {
        createdUrl = url;
        setImageUrl(url);
        setLoadingImg(false);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setImgError("Preview could not load right now. You can still cite the page and line number.");
          setLoadingImg(false);
        }
      });

    return () => {
      controller.abort();
      if (createdUrl) URL.revokeObjectURL(createdUrl);
    };
  }, [jobId, active, zoomedCrop]);

  if (!active) {
    return (
      <div className="rounded-xl border border-slate-200 bg-slate-50 p-5 text-center text-xs text-slate-500">
        Select any question to highlight the exact line on your uploaded page.
      </div>
    );
  }

  const top = clampPct(active.bbox.ymin / 10);
  const left = clampPct(active.bbox.xmin / 10);
  const height = clampPct((active.bbox.ymax - active.bbox.ymin) / 10);
  const width = clampPct((active.bbox.xmax - active.bbox.xmin) / 10);

  return (
    <section
      aria-label="Original scan proof"
      className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">
            {title || "Original Scan Proof"}
          </h3>
          <p className="text-xs text-slate-500">
            {active.doc_role === "discharge_summary" ? "Discharge Summary" : "Bill"} Page{" "}
            {active.page_index + 1}
            {active.line_index ? `, Line ${active.line_index}` : ""}
          </p>
        </div>

        <button
          type="button"
          onClick={() => setZoomedCrop((z) => !z)}
          className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg border border-slate-300 bg-slate-50 px-3 text-xs font-semibold text-slate-800 hover:bg-slate-100"
        >
          {zoomedCrop ? (
            <>
              <Minimize2 className="h-4 w-4" aria-hidden="true" />
              Full Page
            </>
          ) : (
            <>
              <ZoomIn className="h-4 w-4" aria-hidden="true" />
              Zoom to Highlight
            </>
          )}
        </button>
      </div>

      {evidenceList.length > 1 && (
        <div className="mt-3 flex flex-wrap gap-2" role="tablist" aria-label="Related evidence pages">
          {evidenceList.map((ev, idx) => (
            <button
              key={`${ev.doc_role}-${ev.page_index}-${idx}`}
              type="button"
              role="tab"
              aria-selected={idx === activeIdx}
              onClick={() => setActiveIdx(idx)}
              className={`min-h-[40px] rounded-lg border px-3 text-xs font-medium transition ${
                idx === activeIdx
                  ? "border-brand bg-teal-50 text-teal-900"
                  : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
              }`}
            >
              {ev.doc_role === "discharge_summary" ? "Discharge Summary" : "Bill"} p.
              {ev.page_index + 1}
            </button>
          ))}
        </div>
      )}

      <div className="mt-3 relative overflow-hidden rounded-lg border border-slate-200 bg-slate-100 min-h-[240px] flex items-center justify-center">
        {loadingImg && (
          <div className="h-64 w-full animate-pulse bg-slate-200" aria-label="Loading preview" />
        )}
        {!loadingImg && imgError && (
          <div className="p-6 text-center text-xs text-slate-600">{imgError}</div>
        )}
        {!loadingImg && !imgError && imageUrl && (
          <div className="relative w-full">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={imageUrl}
              alt={`Highlighted scan region on page ${active.page_index + 1}`}
              className="block w-full h-auto"
            />
            {!zoomedCrop && (
              <div
                data-testid="highlight-overlay"
                style={{
                  top: `${top}%`,
                  left: `${left}%`,
                  width: `${width}%`,
                  height: `${height}%`,
                }}
                className="pointer-events-none absolute rounded border-2 border-amber-500 bg-amber-400/20 shadow-sm"
              />
            )}
          </div>
        )}
      </div>

      <p className="mt-2.5 flex items-center gap-1.5 text-xs text-slate-600">
        <Maximize2 className="h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
        <span className="truncate">{active.excerpt}</span>
      </p>
    </section>
  );
}
