import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { BBoxViewer } from "@/components/BBoxViewer";
import * as apiClient from "@/lib/apiClient";
import type { EvidenceRef } from "@/types/audit";

describe("BBoxViewer", () => {
  it("projects normalized 0-1000 coordinates into percentage overlays and switches evidence tabs", async () => {
    const fetchSpy = vi
      .spyOn(apiClient, "fetchPageImageBlobUrl")
      .mockResolvedValue("blob:mock-page");
    const revokeSpy = vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => {});

    const evidence: EvidenceRef[] = [
      {
        doc_role: "itemized_bill",
        page_index: 0,
        line_index: 2,
        bbox: { ymin: 250, xmin: 100, ymax: 350, xmax: 900 },
        excerpt: "ICU Bed Charges (Post-Shift)",
      },
      {
        doc_role: "discharge_summary",
        page_index: 1,
        line_index: null,
        bbox: { ymin: 320, xmin: 65, ymax: 380, xmax: 925 },
        excerpt: "Shifted to General Ward on Day 3.",
      },
    ];

    render(<BBoxViewer jobId="job-123" evidenceList={evidence} />);

    await waitFor(() => expect(screen.getByTestId("highlight-overlay")).toBeInTheDocument());
    const overlay = screen.getByTestId("highlight-overlay");
    expect(overlay.style.top).toBe("25%");
    expect(overlay.style.left).toBe("10%");
    expect(overlay.style.height).toBe("10%");
    expect(overlay.style.width).toBe("80%");

    fireEvent.click(screen.getByRole("tab", { name: /Discharge Summary/i }));
    await waitFor(() => expect(fetchSpy).toHaveBeenCalledWith("job-123", 1, undefined, expect.any(AbortSignal)));

    fetchSpy.mockRestore();
    revokeSpy.mockRestore();
  });
});
