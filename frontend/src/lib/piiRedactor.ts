export interface NormalizedBox {
  ymin: number;
  xmin: number;
  ymax: number;
  xmax: number;
}

export async function redactHeaderRegions(
  inputFile: File,
  boxes: NormalizedBox[] = [{ ymin: 0, xmin: 0, ymax: 140, xmax: 650 }]
): Promise<File> {
  if (inputFile.type === "application/pdf" || boxes.length === 0) {
    return inputFile;
  }
  if (typeof window === "undefined" || typeof createImageBitmap !== "function") {
    return inputFile;
  }

  try {
    const bitmap = await createImageBitmap(inputFile);
    const canvas = document.createElement("canvas");
    canvas.width = bitmap.width;
    canvas.height = bitmap.height;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      bitmap.close();
      return inputFile;
    }

    ctx.drawImage(bitmap, 0, 0);
    bitmap.close();

    ctx.fillStyle = "#0F172A";
    for (const rawBox of boxes) {
      const ymin = Math.max(0, Math.min(1000, rawBox.ymin));
      const xmin = Math.max(0, Math.min(1000, rawBox.xmin));
      const ymax = Math.max(ymin, Math.min(1000, rawBox.ymax));
      const xmax = Math.max(xmin, Math.min(1000, rawBox.xmax));
      const x = Math.round((xmin / 1000) * canvas.width);
      const y = Math.round((ymin / 1000) * canvas.height);
      const w = Math.max(1, Math.round(((xmax - xmin) / 1000) * canvas.width));
      const h = Math.max(1, Math.round(((ymax - ymin) / 1000) * canvas.height));
      ctx.fillRect(x, y, w, h);
    }

    const blob = await new Promise<Blob | null>((resolve) =>
      canvas.toBlob((res) => resolve(res), "image/jpeg", 0.9)
    );
    if (!blob) return inputFile;
    return new File([blob], inputFile.name, { type: "image/jpeg" });
  } catch {
    return inputFile;
  }
}
