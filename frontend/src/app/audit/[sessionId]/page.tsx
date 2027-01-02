"use client";

import { use, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  ShieldAlert,
  Trash2,
} from "lucide-react";

import { BBoxViewer } from "@/components/BBoxViewer";
import { FindingCard } from "@/components/FindingCard";
import { QuestionSheetExport } from "@/components/QuestionSheetExport";
import { useAuditSession } from "@/hooks/useAuditSession";
import type { AuditFinding } from "@/types/audit";

function formatInr(raw: string): string {
  const num = Number(raw);
  if (!Number.isFinite(num)) return `Rs. ${raw}`;
  return `Rs. ${num.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export default function AuditResultPage({
  params,
}: {
  params: Promise<{ sessionId: string }>;
}) {
  const { sessionId } = use(params);
  const {
    statusData,
    report,
    loading,
    coldStartNotice,
    error,
    isExpired,
    purged,
    retry,
    purgeNow,
  } = useAuditSession(sessionId);

  const [selectedFinding, setSelectedFinding] = useState<AuditFinding | null>(null);
  const [showAllLines, setShowAllLines] = useState(false);
  const [deleting, setDeleting] = useState(false);

  if (purged || isExpired) {
    return (
      <section className="rounded-xl border border-slate-200 bg-white p-6 text-center shadow-sm">
        <ShieldAlert className="mx-auto h-10 w-10 text-brand" aria-hidden="true" />
        <h1 className="mt-3 text-lg font-semibold text-slate-900">
          {purged ? "Your uploaded pages have been deleted" : "This scan was automatically deleted"}
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          For your family&apos;s privacy, bill scans are never kept permanently. Start a fresh scan
          whenever you need.
        </p>
        <Link
          href="/"
          className="mt-5 inline-flex min-h-[48px] items-center justify-center rounded-xl bg-brand px-6 text-sm font-semibold text-white hover:bg-brand-dark"
        >
          Check Another Bill
        </Link>
      </section>
    );
  }

  if (error && !report) {
    return (
      <section className="rounded-xl border border-amber-200 bg-white p-6 shadow-sm">
        <div className="flex items-start gap-3">
          <AlertCircle className="h-6 w-6 shrink-0 text-amber-600" aria-hidden="true" />
          <div>
            <h1 className="text-base font-semibold text-slate-900">
              We need a quick retry
            </h1>
            <p className="mt-1 text-sm text-slate-600">{error}</p>
            <div className="mt-4 flex flex-wrap gap-3">
              <button
                type="button"
                onClick={retry}
                className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-brand px-4 text-sm font-semibold text-white hover:bg-brand-dark"
              >
                <RefreshCw className="h-4 w-4" aria-hidden="true" />
                Try Again
              </button>
              <Link
                href="/"
                className="inline-flex min-h-[44px] items-center rounded-lg border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-800 hover:bg-slate-50"
              >
                Retake Photos
              </Link>
            </div>
          </div>
        </div>
      </section>
    );
  }

  if (loading && !statusData && !report) {
    return (
      <div className="space-y-4" aria-label="Loading scan status">
        {coldStartNotice && (
          <div
            role="status"
            aria-live="polite"
            className="rounded-xl border border-teal-200 bg-teal-50 p-4 text-sm text-teal-900"
          >
            {coldStartNotice}
          </div>
        )}
        <div className="h-28 rounded-xl bg-slate-200 animate-pulse" />
        <div className="h-48 rounded-xl bg-slate-200 animate-pulse" />
      </div>
    );
  }

  if (!report) {
    const pct = statusData?.progress_pct ?? 10;
    const stage = statusData?.stage_label || "Cleaning up scan...";
    const pagesProcessed = statusData?.processed_pages ?? 0;
    const totalPages = statusData?.total_pages ?? 0;

    return (
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <p className="text-xs font-semibold uppercase tracking-wide text-brand">
          Checking your pages
        </p>
        <h1 className="mt-1.5 text-lg font-semibold text-slate-900">{stage}</h1>
        <p className="mt-1 text-sm text-slate-600">
          {totalPages > 0
            ? `Processed ${pagesProcessed} of ${totalPages} pages`
            : "Preparing your bill summary"}
        </p>

        <div className="mt-4 h-3 w-full overflow-hidden rounded-full bg-slate-100">
          <div
            role="progressbar"
            aria-valuenow={pct}
            aria-valuemin={0}
            aria-valuemax={100}
            style={{ width: `${Math.max(8, pct)}%` }}
            className="h-full rounded-full bg-brand transition-all duration-300"
          />
        </div>

        <ol className="mt-5 grid grid-cols-1 gap-2 text-xs text-slate-600 sm:grid-cols-4">
          <li className={pct >= 15 ? "font-semibold text-teal-900" : ""}>1. Cleaning up scan</li>
          <li className={pct >= 45 ? "font-semibold text-teal-900" : ""}>2. Reading line items</li>
          <li className={pct >= 85 ? "font-semibold text-teal-900" : ""}>3. Checking totals &amp; caps</li>
          <li className={pct >= 95 ? "font-semibold text-teal-900" : ""}>4. Preparing question sheet</li>
        </ol>
      </section>
    );
  }

  const activeFinding = selectedFinding ?? report.findings[0] ?? null;
  const blurryPages = report.pages.filter((p) => !p.quality_ok && p.user_notice);

  return (
    <div className="space-y-6">
      {/* Step 3 Top Summary Card: total checked, flagged amount, and primary questions */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-brand">
              Audit Summary
            </p>
            <h1 className="mt-0.5 text-xl font-bold text-slate-900">
              {report.findings.length === 0
                ? "No billing discrepancies found"
                : `${report.question_sheet.top_questions.length} polite questions ready for the desk`}
            </h1>
          </div>

          <button
            type="button"
            disabled={deleting}
            onClick={async () => {
              setDeleting(true);
              await purgeNow();
            }}
            className="no-print inline-flex min-h-[44px] items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <Trash2 className="h-4 w-4 text-slate-500" aria-hidden="true" />
            {deleting ? "Deleting..." : "Delete My Scan Now"}
          </button>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
            <span className="text-xs text-slate-500">Bill Total Checked</span>
            <p className="mt-1 text-lg font-bold text-slate-900 tabular-nums">
              {formatInr(report.bill_total_inr)}
            </p>
          </div>
          <div className="rounded-lg border border-amber-200 bg-amber-50/70 p-3.5">
            <span className="text-xs text-amber-900">Amount to Clarify</span>
            <p className="mt-1 text-lg font-bold text-amber-950 tabular-nums">
              {formatInr(report.flagged_amount_inr)}
            </p>
          </div>
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
            <span className="text-xs text-slate-500">Priority Questions</span>
            <p className="mt-1 text-lg font-bold text-slate-900 tabular-nums">
              {report.question_sheet.top_questions.length}
            </p>
          </div>
        </div>
      </section>

      {blurryPages.length > 0 && (
        <div
          role="status"
          className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950"
        >
          <p className="font-semibold">Some pages were hard to read clearly</p>
          <ul className="mt-1 list-disc pl-5 text-xs space-y-1">
            {blurryPages.map((p) => (
              <li key={p.page_index}>{p.user_notice}</li>
            ))}
          </ul>
          <Link
            href="/"
            className="mt-2.5 inline-flex min-h-[40px] items-center rounded-lg border border-amber-300 bg-white px-3 text-xs font-semibold text-amber-950 hover:bg-amber-100"
          >
            Retake Unclear Pages
          </Link>
        </div>
      )}

      <QuestionSheetExport sheet={report.question_sheet} />

      {report.findings.length > 0 && (
        <section className="no-print grid grid-cols-1 gap-5 lg:grid-cols-12">
          <div className="space-y-3 lg:col-span-6">
            <h2 className="text-sm font-semibold text-slate-900">
              Detailed Questions ({report.findings.length})
            </h2>
            {report.findings.map((finding) => (
              <FindingCard
                key={finding.id}
                finding={finding}
                isSelected={activeFinding?.id === finding.id}
                onSelect={setSelectedFinding}
              />
            ))}
          </div>

          <div className="lg:col-span-6">
            <div className="lg:sticky lg:top-4">
              <BBoxViewer
                jobId={report.job_id}
                evidenceList={activeFinding?.evidence || []}
                title={activeFinding ? `Proof for: ${activeFinding.title}` : "Original Scan Proof"}
              />
            </div>
          </div>
        </section>
      )}

      {report.line_items.length > 0 && (
        <section className="no-print rounded-xl border border-slate-200 bg-white shadow-sm">
          <button
            type="button"
            onClick={() => setShowAllLines((v) => !v)}
            className="flex min-h-[48px] w-full items-center justify-between px-4 py-3 text-left text-sm font-semibold text-slate-900 hover:bg-slate-50 rounded-xl"
          >
            <span>All Checked Bill Lines ({report.line_items.length})</span>
            {showAllLines ? (
              <ChevronUp className="h-4 w-4 text-slate-500" />
            ) : (
              <ChevronDown className="h-4 w-4 text-slate-500" />
            )}
          </button>

          {showAllLines && (
            <div className="overflow-x-auto border-t border-slate-200">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                <thead className="bg-slate-50 text-slate-600">
                  <tr>
                    <th className="px-4 py-2.5 font-semibold">Page / Line</th>
                    <th className="px-4 py-2.5 font-semibold">Item Description</th>
                    <th className="px-4 py-2.5 font-semibold">Date</th>
                    <th className="px-4 py-2.5 font-semibold text-right">Qty</th>
                    <th className="px-4 py-2.5 font-semibold text-right">Rate</th>
                    <th className="px-4 py-2.5 font-semibold text-right">Total</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {report.line_items.map((item) => (
                    <tr key={`${item.page_index}-${item.line_index}`}>
                      <td className="px-4 py-2.5 text-slate-500 whitespace-nowrap">
                        p.{item.page_index + 1} L{item.line_index}
                      </td>
                      <td className="px-4 py-2.5 text-slate-900">{item.description}</td>
                      <td className="px-4 py-2.5 text-slate-500 whitespace-nowrap">
                        {item.service_date || "-"}
                      </td>
                      <td className="px-4 py-2.5 text-right text-slate-700 tabular-nums">
                        {item.qty || "-"}
                      </td>
                      <td className="px-4 py-2.5 text-right text-slate-700 tabular-nums">
                        {item.unit_rate || "-"}
                      </td>
                      <td className="px-4 py-2.5 text-right font-medium text-slate-900 tabular-nums">
                        {item.line_total || "-"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
