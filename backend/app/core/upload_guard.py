import io
import re
from dataclasses import dataclass
from typing import Literal

from fastapi import HTTPException, status
from PIL import Image, ImageOps

DetectedFormat = Literal["jpeg", "png", "webp", "pdf"]

_DANGEROUS_PDF_TOKENS = re.compile(rb"/(?:JavaScript|JS|Launch|EmbeddedFile|OpenAction)\b")


@dataclass(frozen=True)
class SanitizedUpload:
    content: bytes
    detected_format: DetectedFormat
    mime_type: str
    width_px: int
    height_px: int


def sniff_magic_bytes(data: bytes) -> DetectedFormat:
    if len(data) < 12:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty or unreadable.",
        )
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data.startswith(b"%PDF-"):
        return "pdf"
    raise HTTPException(
        status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        detail="Unsupported file format. Please upload a clear JPEG, PNG, WEBP photo, or PDF.",
    )


def sanitize_upload_bytes(
    raw_bytes: bytes,
    max_bytes: int,
    max_pixels: int,
) -> SanitizedUpload:
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="One of your files exceeds the 15 MB limit. Please retake or compress the photo.",
        )

    fmt = sniff_magic_bytes(raw_bytes)
    if fmt == "pdf":
        if b"%%EOF" not in raw_bytes[-2048:] or _DANGEROUS_PDF_TOKENS.search(raw_bytes):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This PDF appears malformed or unsafe. Please export a standard flat PDF or snap photos.",
            )
        return SanitizedUpload(
            content=raw_bytes,
            detected_format="pdf",
            mime_type="application/pdf",
            width_px=0,
            height_px=0,
        )

    # Guard against decompression bombs before Pillow decodes full raster memory.
    previous_limit = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = max_pixels
    try:
        with Image.open(io.BytesIO(raw_bytes)) as opened:
            opened.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img:
            if img.width * img.height > max_pixels:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Image resolution is too large to process safely.",
                )
            transposed = ImageOps.exif_transpose(img)
            rgb = transposed.convert("RGB")
            out = io.BytesIO()
            # Fresh JPEG re-encode strips all EXIF, GPS, ICC comments, and trailing bytes.
            rgb.save(out, format="JPEG", quality=90, optimize=True)
            clean_bytes = out.getvalue()
            return SanitizedUpload(
                content=clean_bytes,
                detected_format=fmt,
                mime_type="image/jpeg",
                width_px=rgb.width,
                height_px=rgb.height,
            )
    except HTTPException:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image resolution exceeds safe limits.",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="We could not read that image file. Please retake the photo and try again.",
        ) from exc
    finally:
        Image.MAX_IMAGE_PIXELS = previous_limit
