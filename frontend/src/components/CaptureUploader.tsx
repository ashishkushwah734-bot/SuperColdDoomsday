"use client";

import { useRef, useState } from "react";
import { ArrowLeft, ArrowRight, Camera, FileText, Trash2, Upload } from "lucide-react";

import { compressBillFile } from "@/lib/imageCompression";
import { redactHeaderRegions } from "@/lib/piiRedactor";
import type { DocRole, QueuedPage } from "@/types/audit";

interface CaptureUploaderProps {
  pages: QueuedPage[];
  maxPages?: number;
  disabled?: boolean;
  onAddPages: (items: QueuedPage[]) => void;
  onRemovePage: (id: string) => void;
  onMovePage: (id: string, direction: "left" | "right") => void;
  onUpdateRole: (id: string, role: Exclude<DocRole, "unreadable">) => void;
}

const ROLE_OPTIONS: { value: Exclude<DocRole, "unreadable">; label: string }[] = [
  { value: "itemized_bill", label: "Hospital Bill" },
  { value: "discharge_summary", label: "Discharge Summary" },
  { value: "pharmacy_receipt", label: "Pharmacy Receipt" },
];

export function CaptureUploader({
  pages,
  maxPages = 20,
  disabled = false,
  onAddPages,
  onRemovePage,
  onMovePage,
  onUpdateRole,
}: CaptureUploaderProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const cameraInputRef = useRef<HTMLInputElement | null>(null);
  const [defaultRole, setDefaultRole] = useState<Exclude<DocRole, "unreadable">>("itemized_bill");
  const [maskTop, setMaskTop] = useState(true);
  const [busy, setBusy] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  async function processFileList(fileList: FileList | null) {
    if (!fileList || fileList.length === 0) return;
    setLocalError(null);

    const remaining = maxPages - pages.length;
    if (remaining <= 0) {
      setLocalError(`You can check up to ${maxPages} pages in one scan.`);
      return;
    }

    const chosen = Array.from(fileList).slice(0, remaining);
    if (fileList.length > remaining) {
      setLocalError(`Only the first ${remaining} pages were added (limit is ${maxPages} pages).`);
    }

    setBusy(true);
    try {
      const prepared: QueuedPage[] = [];
      for (const rawFile of chosen) {
        const compressed = await compressBillFile(rawFile);
        const readyFile = maskTop
          ? await redactHeaderRegions(compressed.file)
          : compressed.file;
        const previewUrl =
          readyFile.type === "application/pdf" ? "" : URL.createObjectURL(readyFile);
        prepared.push({
          id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
          file: readyFile,
          previewUrl,
          docRole: defaultRole,
          originalBytes: compressed.originalBytes,
          compressedBytes: readyFile.size,
          maskTopHeader: maskTop,
        });
      }
      onAddPages(prepared);
    } catch (err) {
      setLocalError(
        err instanceof Error
          ? err.message
          : "Could not read one of the selected files. Please try another photo."
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <section
      aria-labelledby="capture-heading"
      className="rounded-xl border border-slate-200 bg-white p-4 sm:p-6 shadow-sm"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="capture-heading" className="text-base font-semibold text-slate-900">
            Add your bill &amp; discharge pages
          </h2>
          <p className="mt-1 text-xs text-slate-600">
            Hold your phone flat above each page in clear light. You can add both bill pages and
            the discharge summary.
          </p>
        </div>

        <label className="inline-flex min-h-[44px] cursor-pointer items-center gap-2 text-xs font-medium text-slate-700">
          <input
            type="checkbox"
            checked={maskTop}
            onChange={(e) => setMaskTop(e.target.checked)}
            className="h-4 w-4 rounded border-slate-300 text-brand focus:ring-brand"
          />
          Hide top patient header before upload
        </label>
      </div>

      <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label="Document type for next pages">
        {ROLE_OPTIONS.map((opt) => (
          <button
            key={opt.value}
            type="button"
            onClick={() => setDefaultRole(opt.value)}
            className={`min-h-[44px] rounded-lg border px-3.5 text-sm font-medium transition ${
              defaultRole === opt.value
                ? "border-brand bg-teal-50 text-teal-900"
                : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
            }`}
          >
            {opt.label}
          </button>
        ))}
      </div>

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          if (!disabled) {
            void processFileList(e.dataTransfer.files);
          }
        }}
        className={`mt-4 rounded-xl border-2 border-dashed p-5 text-center transition ${
          dragActive ? "border-brand bg-teal-50/50" : "border-slate-300 bg-slate-50/70"
        }`}
      >
        <div className="mx-auto mb-3 max-w-xs rounded-lg border border-slate-200 bg-white/80 px-3 py-2 text-xs text-slate-500">
          Alignment guide: keep all four corners of the paper bill inside your frame
        </div>

        <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
          <button
            type="button"
            disabled={disabled || busy}
            onClick={() => cameraInputRef.current?.click()}
            className="inline-flex min-h-[48px] w-full sm:w-auto items-center justify-center gap-2 rounded-xl bg-brand px-5 py-3 text-sm font-semibold text-white shadow-sm hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Camera className="h-5 w-5" aria-hidden="true" />
            {busy ? "Preparing photo..." : "Scan or Upload Bill"}
          </button>

          <button
            type="button"
            disabled={disabled || busy}
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex min-h-[48px] w-full sm:w-auto items-center justify-center gap-2 rounded-xl border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-800 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Upload className="h-4 w-4" aria-hidden="true" />
            Choose Files / PDF
          </button>
        </div>

        <p className="mt-2.5 text-xs text-slate-500">
          Or drag and drop photos here ({pages.length} of {maxPages} pages added)
        </p>

        <input
          ref={cameraInputRef}
          type="file"
          accept="image/*"
          capture="environment"
          multiple
          aria-label="Capture photo with camera"
          className="hidden"
          onChange={(e) => {
            void processFileList(e.target.files);
            e.target.value = "";
          }}
        />
        <input
          ref={fileInputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp,application/pdf"
          multiple
          aria-label="Select bill files from device"
          className="hidden"
          onChange={(e) => {
            void processFileList(e.target.files);
            e.target.value = "";
          }}
        />
      </div>

      {localError && (
        <p role="alert" className="mt-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          {localError}
        </p>
      )}

      {pages.length > 0 && (
        <div className="mt-5">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Ready to check ({pages.length} {pages.length === 1 ? "page" : "pages"})
          </h3>
          <ul className="mt-2.5 grid grid-cols-1 gap-3 sm:grid-cols-2">
            {pages.map((page, index) => (
              <li
                key={page.id}
                className="flex items-center gap-3 rounded-xl border border-slate-200 bg-slate-50 p-2.5"
              >
                <div className="h-16 w-14 shrink-0 overflow-hidden rounded-lg border border-slate-200 bg-white flex items-center justify-center">
                  {page.previewUrl ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={page.previewUrl}
                      alt={`Page ${index + 1} preview`}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <FileText className="h-6 w-6 text-slate-400" aria-hidden="true" />
                  )}
                </div>

                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-xs font-semibold text-slate-900">
                      Page {index + 1}
                    </span>
                    <span className="text-[11px] text-slate-500">
                      {Math.max(1, Math.round(page.compressedBytes / 1024))} KB
                    </span>
                  </div>
                  <select
                    aria-label={`Page ${index + 1} document type`}
                    value={page.docRole}
                    onChange={(e) =>
                      onUpdateRole(page.id, e.target.value as Exclude<DocRole, "unreadable">)
                    }
                    className="mt-1.5 min-h-[36px] w-full rounded-md border border-slate-300 bg-white px-2 text-xs text-slate-800"
                  >
                    {ROLE_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="flex flex-col gap-1">
                  <div className="flex gap-1">
                    <button
                      type="button"
                      disabled={index === 0}
                      onClick={() => onMovePage(page.id, "left")}
                      aria-label={`Move page ${index + 1} earlier`}
                      className="inline-flex h-11 w-11 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-100 disabled:opacity-35"
                    >
                      <ArrowLeft className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      disabled={index === pages.length - 1}
                      onClick={() => onMovePage(page.id, "right")}
                      aria-label={`Move page ${index + 1} later`}
                      className="inline-flex h-11 w-11 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-100 disabled:opacity-35"
                    >
                      <ArrowRight className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => onRemovePage(page.id)}
                      aria-label={`Remove page ${index + 1}`}
                      className="inline-flex h-11 w-11 items-center justify-center rounded-lg border border-red-200 bg-white text-red-600 hover:bg-red-50"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
