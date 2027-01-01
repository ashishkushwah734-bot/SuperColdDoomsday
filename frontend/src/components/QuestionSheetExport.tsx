"use client";

import { useState } from "react";
import { Check, CheckCircle2, Copy, Download, Printer } from "lucide-react";
import { jsPDF } from "jspdf";

import type { QuestionSheetResponse } from "@/types/audit";

interface QuestionSheetExportProps {
  sheet: QuestionSheetResponse;
}

export function QuestionSheetExport({ sheet }: QuestionSheetExportProps) {
  const [copied, setCopied] = useState(false);

  function buildPlainText(): string {
    const lines = [
      "MedRecon Billing Desk Question Sheet",
      `Bill Total Checked: Rs. ${sheet.bill_total_inr}`,
      `Amount to Clarify: Rs. ${sheet.flagged_total_inr}`,
      "",
    ];
    if (sheet.top_questions.length === 0) {
      lines.push(sheet.clean_bill_summary || "No billing discrepancies detected.");
    } else {
      for (const item of sheet.top_questions) {
        lines.push(`${item.rank}. [${item.citation_label}] ${item.heading}`);
        lines.push(`   ${item.question_text}`);
        if (Number(item.amount_in_question_inr) > 0) {
          lines.push(`   Amount in question: Rs. ${item.amount_in_question_inr}`);
        }
        lines.push("");
      }
    }
    lines.push(sheet.disclaimer);
    return lines.join("\n");
  }

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(buildPlainText());
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      // Fallback ignored if clipboard permissions are blocked in headless browsers.
    }
  }

  function handleDownloadPdf() {
    const doc = new jsPDF({ unit: "pt", format: "a4" });
    const margin = 44;
    const maxWidth = 507;
    let y = 52;

    doc.setFont("helvetica", "bold");
    doc.setFontSize(16);
    doc.text("Billing Desk Clarification Sheet", margin, y);
    y += 22;

    doc.setFont("helvetica", "normal");
    doc.setFontSize(10);
    doc.text(
      `Bill Total Checked: Rs. ${sheet.bill_total_inr}   |   Amount to Clarify: Rs. ${sheet.flagged_total_inr}`,
      margin,
      y
    );
    y += 24;

    if (sheet.top_questions.length === 0) {
      const cleanLines = doc.splitTextToSize(
        sheet.clean_bill_summary || "No discrepancies detected.",
        maxWidth
      );
      doc.setFontSize(11);
      doc.text(cleanLines, margin, y);
      y += cleanLines.length * 16 + 16;
    } else {
      for (const item of sheet.top_questions) {
        if (y > 740) {
          doc.addPage();
          y = 52;
        }
        doc.setFont("helvetica", "bold");
        doc.setFontSize(11);
        const head = doc.splitTextToSize(
          `${item.rank}. ${item.heading} (${item.citation_label})`,
          maxWidth
        );
        doc.text(head, margin, y);
        y += head.length * 14 + 4;

        doc.setFont("helvetica", "normal");
        doc.setFontSize(10);
        const body = doc.splitTextToSize(item.question_text, maxWidth);
        doc.text(body, margin, y);
        y += body.length * 14 + 12;
      }
    }

    if (y > 760) {
      doc.addPage();
      y = 52;
    }
    doc.setFontSize(8.5);
    const disclaimerLines = doc.splitTextToSize(sheet.disclaimer, maxWidth);
    doc.text(disclaimerLines, margin, y + 10);

    doc.save(`medrecon-question-sheet-${sheet.job_id.slice(0, 8)}.pdf`);
  }

  return (
    <section
      aria-labelledby="question-sheet-heading"
      className="print-sheet rounded-xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4">
        <div>
          <h2 id="question-sheet-heading" className="text-base font-semibold text-slate-900">
            Polite Billing Desk Question Sheet
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Calm, factual points you can show or ask at the billing counter
          </p>
        </div>

        <div className="no-print flex flex-wrap gap-2">
          <button
            type="button"
            onClick={handleDownloadPdf}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg bg-brand px-4 text-xs font-semibold text-white hover:bg-brand-dark"
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            Download Printable PDF
          </button>

          <button
            type="button"
            onClick={() => void handleCopy()}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 text-xs font-semibold text-slate-800 hover:bg-slate-50"
          >
            {copied ? (
              <>
                <Check className="h-4 w-4 text-brand" aria-hidden="true" />
                Copied
              </>
            ) : (
              <>
                <Copy className="h-4 w-4" aria-hidden="true" />
                Copy Summary
              </>
            )}
          </button>

          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 text-xs font-semibold text-slate-800 hover:bg-slate-50"
          >
            <Printer className="h-4 w-4" aria-hidden="true" />
            Print
          </button>
        </div>
      </div>

      {sheet.top_questions.length === 0 ? (
        <div className="mt-4 flex items-start gap-3 rounded-xl border border-teal-200 bg-teal-50 p-4 text-sm text-teal-950">
          <CheckCircle2 className="h-5 w-5 shrink-0 text-brand mt-0.5" aria-hidden="true" />
          <div>
            <p className="font-semibold">Everything checked looks consistent</p>
            <p className="mt-1 text-xs leading-relaxed text-teal-900">
              {sheet.clean_bill_summary}
            </p>
          </div>
        </div>
      ) : (
        <ol className="mt-4 space-y-3">
          {sheet.top_questions.map((item) => (
            <li
              key={item.finding_id}
              className="rounded-lg border border-slate-200 bg-slate-50 p-3.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold text-brand">{item.citation_label}</span>
                {Number(item.amount_in_question_inr) > 0 && (
                  <span className="text-xs font-semibold text-slate-800 tabular-nums">
                    Rs. {Number(item.amount_in_question_inr).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                  </span>
                )}
              </div>
              <p className="mt-1 text-sm font-semibold text-slate-900">
                {item.rank}. {item.heading}
              </p>
              <p className="mt-1 text-sm leading-relaxed text-slate-700">{item.question_text}</p>
            </li>
          ))}
        </ol>
      )}

      <p className="mt-4 text-xs leading-relaxed text-slate-500">{sheet.disclaimer}</p>
    </section>
  );
}
