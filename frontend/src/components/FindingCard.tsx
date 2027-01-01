"use client";

import { Eye } from "lucide-react";

import type { AuditFinding } from "@/types/audit";

interface FindingCardProps {
  finding: AuditFinding;
  isSelected: boolean;
  onSelect: (finding: AuditFinding) => void;
}

const CATEGORY_LABEL: Record<AuditFinding["category"], string> = {
  arithmetic_mismatch: "Calculation Check",
  total_mismatch: "Bill Total Check",
  exact_duplicate: "Possible Duplicate",
  temporal_ward_mismatch: "Room Date Check",
  temporal_device_mismatch: "Equipment Date Check",
  lab_unbundling: "Lab Panel Check",
  nppa_statutory_check: "Govt Price Cap Check",
  cghs_advisory_reference: "Public Reference Note",
};

export function FindingCard({ finding, isSelected, onSelect }: FindingCardProps) {
  const amountNum = Number(finding.impact_inr || "0");
  const formattedInr = Number.isFinite(amountNum) && amountNum > 0
    ? `Rs. ${amountNum.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
    : null;

  return (
    <article
      className={`rounded-xl border p-4 transition ${
        isSelected
          ? "border-brand bg-teal-50/40 ring-1 ring-brand"
          : "border-slate-200 bg-white hover:border-slate-300"
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${
              finding.is_advisory_cghs
                ? "bg-slate-100 text-slate-700"
                : "bg-amber-50 text-amber-900 border border-amber-200"
            }`}
          >
            {CATEGORY_LABEL[finding.category]}
          </span>
          {finding.is_statutory_nppa && (
            <span className="inline-flex items-center rounded-full bg-teal-50 px-2.5 py-0.5 text-xs font-medium text-teal-800 border border-teal-200">
              NPPA Price Cap
            </span>
          )}
        </div>

        {formattedInr && (
          <span className="text-sm font-semibold text-slate-900 tabular-nums">
            {formattedInr}
          </span>
        )}
      </div>

      <h3 className="mt-2.5 text-sm font-semibold text-slate-900">{finding.title}</h3>
      <p className="mt-1.5 text-sm leading-relaxed text-slate-700">{finding.polite_question}</p>

      {finding.is_advisory_cghs && (
        <p className="mt-1.5 text-xs text-slate-500">
          Public reference rate shown for comparison only; private hospital charges vary.
        </p>
      )}

      {finding.evidence.length > 0 && (
        <div className="mt-3">
          <button
            type="button"
            onClick={() => onSelect(finding)}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 text-xs font-semibold text-slate-800 hover:bg-slate-50"
          >
            <Eye className="h-4 w-4 text-brand" aria-hidden="true" />
            {isSelected ? "Showing on Scan" : "Show on Original Page"}
          </button>
        </div>
      )}
    </article>
  );
}
