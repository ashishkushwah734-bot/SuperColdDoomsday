export interface CompressedImageResult {
  file: File;
  originalBytes: number;
  compressedBytes: number;
  width: number;
  height: number;
}

const DEFAULT_MAX_BYTES =
  Number(process.env.NEXT_PUBLIC_MAX_CLIENT_IMAGE_KB || 650) * 1024;
const ALLOWED_IMAGE_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);

export async function compressBillFile(
  inputFile: File,
  maxBytes = DEFAULT_MAX_BYTES,
  maxEdgePx = 2000
): Promise<CompressedImageResult> {
  if (inputFile.type === "application/pdf") {
    return {
      file: inputFile,
      originalBytes: inputFile.size,
      compressedBytes: inputFile.size,
      width: 0,
      height: 0,
    };
  }

  if (!ALLOWED_IMAGE_TYPES.has(inputFile.type) && !/\.(jpe?g|png|webp)$/i.test(inputFile.name)) {
    throw new Error("Please select a photo (JPEG, PNG, or WEBP) or a PDF file.");
  }

  if (typeof window === "undefined" || typeof createImageBitmap !== "function") {
    return {
      file: inputFile,
      originalBytes: inputFile.size,
      compressedBytes: inputFile.size,
      width: 0,
      height: 0,
    };
  }

  try {
    const bitmap = await createImageBitmap(inputFile);
    const scale = Math.min(1, maxEdgePx / Math.max(bitmap.width, bitmap.height));
    const targetW = Math.max(1, Math.round(bitmap.width * scale));
    const targetH = Math.max(1, Math.round(bitmap.height * scale));

    const canvas = document.createElement("canvas");
    canvas.width = targetW;
    canvas.height = targetH;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      bitmap.close();
      return {
        file: inputFile,
        originalBytes: inputFile.size,
        compressedBytes: inputFile.size,
        width: bitmap.width,
        height: bitmap.height,
      };
    }

    ctx.drawImage(bitmap, 0, 0, targetW, targetH);
    bitmap.close();

    let quality = 0.88;
    let blob: Blob | null = null;
    for (let i = 0; i < 4; i += 1) {
      blob = await new Promise<Blob | null>((resolve) =>
        canvas.toBlob((res) => resolve(res), "image/jpeg", quality)
      );
      if (blob && blob.size <= maxBytes) break;
      quality -= 0.12;
    }

    if (!blob) {
      return {
        file: inputFile,
        originalBytes: inputFile.size,
        compressedBytes: inputFile.size,
        width: targetW,
        height: targetH,
      };
    }

    const baseName = inputFile.name.replace(/\.[^.]+$/, "") || "scan";
    const compressedFile = new File([blob], `${baseName}.jpg`, { type: "image/jpeg" });
    return {
      file: compressedFile,
      originalBytes: inputFile.size,
      compressedBytes: compressedFile.size,
      width: targetW,
      height: targetH,
    };
  } catch {
    return {
      file: inputFile,
      originalBytes: inputFile.size,
      compressedBytes: inputFile.size,
      width: 0,
      height: 0,
    };
  }
}
