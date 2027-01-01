import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const saveSpy = vi.fn();
const textSpy = vi.fn();
vi.mock("jspdf", () => {
  return {
    jsPDF: class MockJsPdf {
      setFont() {}
      setFontSize() {}
      splitTextToSize(text: string) {
        return [text];
      }
      text(...args: unknown[]) {
        textSpy(...args);
      }
      addPage() {}
      save(name: string) {
        saveSpy(name);
      }
    },
  };
});

import { QuestionSheetExport } from "@/components/QuestionSheetExport";
import type { QuestionSheetResponse } from "@/types/audit";

describe("QuestionSheetExport", () => {
  it("renders reassuring state for clean bills", () => {
    const cleanSheet: QuestionSheetResponse = {
      job_id: "11111111-1111-1111-1111-111111111111",
      generated_at: "2027-01-01T00:00:00Z",
      bill_total_inr: "14500.00",
      flagged_total_inr: "0.00",
      top_questions: [],
      clean_bill_summary: "All checked quantities and totals look consistent.",
      disclaimer: "Clarification aid only; not medical or legal advice.",
    };

    render(<QuestionSheetExport sheet={cleanSheet} />);
    expect(screen.getByText(/Everything checked looks consistent/i)).toBeInTheDocument();
  });

  it("renders numbered questions and exports a client PDF without network calls", () => {
    saveSpy.mockClear();
    const sheet: QuestionSheetResponse = {
      job_id: "22222222-2222-2222-2222-222222222222",
      generated_at: "2027-01-01T00:00:00Z",
      bill_total_inr: "88350.00",
      flagged_total_inr: "29554.67",
      top_questions: [
        {
          rank: 1,
          finding_id: "math-p0-l5",
          heading: "Line Total Mismatch (Page 1, Line 5)",
          question_text: "Could you verify the quantity times rate calculation for CSSD Pack?",
          citation_label: "Bill Page 1, Line 5",
          amount_in_question_inr: "300.00",
          is_statutory_nppa: false,
          is_advisory_cghs: false,
        },
      ],
      clean_bill_summary: null,
      disclaimer: "Clarification aid only; not medical or legal advice.",
    };

    render(<QuestionSheetExport sheet={sheet} />);
    expect(screen.getByText(/1\. Line Total Mismatch/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Download Printable PDF/i }));
    expect(saveSpy).toHaveBeenCalledWith("medrecon-question-sheet-22222222.pdf");
  });
});
