import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { CaptureUploader } from "@/components/CaptureUploader";
import type { QueuedPage } from "@/types/audit";

vi.mock("@/lib/imageCompression", () => ({
  compressBillFile: vi.fn(async (file: File) => ({
    file,
    originalBytes: file.size,
    compressedBytes: file.size,
    width: 800,
    height: 1000,
  })),
}));

vi.mock("@/lib/piiRedactor", () => ({
  redactHeaderRegions: vi.fn(async (file: File) => file),
}));

describe("CaptureUploader", () => {
  it("disables scan and file buttons when consent is not granted", () => {
    render(
      <CaptureUploader
        pages={[]}
        disabled={true}
        onAddPages={vi.fn()}
        onRemovePage={vi.fn()}
        onMovePage={vi.fn()}
        onUpdateRole={vi.fn()}
      />
    );

    expect(screen.getByRole("button", { name: /Scan or Upload Bill/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: /Choose Files/i })).toBeDisabled();
  });

  it("queues selected image files and allows removing queued pages", async () => {
    const onAddPages = vi.fn();
    const onRemovePage = vi.fn();
    const createObjectUrlSpy = vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:preview-1");

    const { rerender } = render(
      <CaptureUploader
        pages={[]}
        disabled={false}
        onAddPages={onAddPages}
        onRemovePage={onRemovePage}
        onMovePage={vi.fn()}
        onUpdateRole={vi.fn()}
      />
    );

    const fileInput = screen.getByLabelText("Select bill files from device");
    const sample = new File([new Uint8Array([1, 2, 3])], "bill-p1.jpg", { type: "image/jpeg" });
    fireEvent.change(fileInput, { target: { files: [sample] } });

    await waitFor(() => expect(onAddPages).toHaveBeenCalledTimes(1));
    const added = onAddPages.mock.calls[0]?.[0] as QueuedPage[];
    expect(added).toHaveLength(1);
    expect(added[0]?.docRole).toBe("itemized_bill");

    rerender(
      <CaptureUploader
        pages={added}
        disabled={false}
        onAddPages={onAddPages}
        onRemovePage={onRemovePage}
        onMovePage={vi.fn()}
        onUpdateRole={vi.fn()}
      />
    );

    const removeBtn = screen.getByRole("button", { name: "Remove page 1" });
    fireEvent.click(removeBtn);
    expect(onRemovePage).toHaveBeenCalledWith(added[0]?.id);
    createObjectUrlSpy.mockRestore();
  });
});
