import gc
import math
from dataclasses import dataclass

import cv2
import numpy as np
from backend.app.schemas.extraction import BoundingBox2D


class ImageDecodeError(ValueError):
    pass


@dataclass(frozen=True)
class PreprocessedPageResult:
    page_index: int
    cleaned_bytes: bytes
    width_px: int
    height_px: int
    blur_score: float
    glare_ratio: float
    quality_ok: bool


def _order_quad_points(pts: np.ndarray) -> np.ndarray:
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


def _four_point_deskew(image: np.ndarray) -> np.ndarray:
    h, w = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    edged = cv2.Canny(blurred, 50, 150)
    contours, _ = cv2.findContours(edged, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return image

    img_area = float(h * w)
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:5]:
        area = cv2.contourArea(contour)
        if area < img_area * 0.40:
            break
        peri = cv2.arcLength(contour, True)
        approx = cv2.approxPolyDP(contour, 0.02 * peri, True)
        if len(approx) == 4:
            rect = _order_quad_points(approx.reshape(4, 2).astype("float32"))
            tl, tr, br, bl = rect
            max_w = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
            max_h = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
            if max_w < 200 or max_h < 200:
                continue
            dst = np.array(
                [[0, 0], [max_w - 1, 0], [max_w - 1, max_h - 1], [0, max_h - 1]],
                dtype="float32",
            )
            matrix = cv2.getPerspectiveTransform(rect, dst)
            return cv2.warpPerspective(image, matrix, (max_w, max_h))
    return image


def _correct_small_text_skew(image: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 50, 150, apertureSize=3)
    lines = cv2.HoughLinesP(
        edges, 1, math.pi / 180.0, threshold=100, minLineLength=80, maxLineGap=10
    )
    if lines is None or len(lines) < 3:
        return image

    angles: list[float] = []
    for x1, y1, x2, y2 in lines.reshape(-1, 4)[:40]:
        if abs(int(x2) - int(x1)) < 20:
            continue
        angle = math.degrees(math.atan2(float(int(y2) - int(y1)), float(int(x2) - int(x1))))
        if -12.0 <= angle <= 12.0:
            angles.append(angle)

    if len(angles) < 3:
        return image
    median_angle = float(np.median(angles))
    if abs(median_angle) < 0.4:
        return image

    h, w = image.shape[:2]
    center = (w / 2.0, h / 2.0)
    rot_matrix = cv2.getRotationMatrix2D(center, median_angle, 1.0)
    return cv2.warpAffine(
        image,
        rot_matrix,
        (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )


def _enhance_thermal_and_shadows(image: np.ndarray) -> np.ndarray:
    # Suppress blue/purple rubber stamp saturation slightly before extracting luminance.
    b_ch, g_ch, r_ch = cv2.split(image)
    blue_excess = cv2.subtract(b_ch, g_ch)
    luma_base = np.where(
        blue_excess > 35, np.maximum(r_ch, g_ch), cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    )

    # Normalize uneven shadow gradients via large-kernel morphological background division.
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31))
    background = cv2.morphologyEx(luma_base, cv2.MORPH_CLOSE, kernel)
    normalized = cv2.divide(
        luma_base.astype(np.float32), np.maximum(background.astype(np.float32), 1.0)
    )
    shadow_free = np.clip(normalized * 245.0, 0, 255).astype(np.uint8)

    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
    enhanced_luma = clahe.apply(shadow_free)

    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    _, a_ch, b_lab = cv2.split(lab)
    merged = cv2.merge((enhanced_luma, a_ch, b_lab))
    return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)


def preprocess_page_bytes(
    raw_bytes: bytes,
    page_index: int,
    min_blur_score: float = 80.0,
) -> PreprocessedPageResult:
    if not raw_bytes:
        raise ImageDecodeError("Empty image payload")

    arr = np.frombuffer(raw_bytes, dtype=np.uint8)
    decoded = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if decoded is None:
        raise ImageDecodeError("Could not decode image bytes")

    warped = _four_point_deskew(decoded)
    deskewed = _correct_small_text_skew(warped)
    enhanced = _enhance_thermal_and_shadows(deskewed)

    gray = cv2.cvtColor(deskewed, cv2.COLOR_BGR2GRAY)
    lap = cv2.Laplacian(gray, cv2.CV_64F)
    gh, gw = gray.shape[:2]
    row_step = max(1, gh // 8)
    col_step = max(1, gw // 8)
    tile_vars: list[float] = []
    for r in range(0, gh, row_step):
        for c in range(0, gw, col_step):
            tile = lap[r : r + row_step, c : c + col_step]
            if tile.size > 0:
                tile_vars.append(float(tile.var()))
    # Mean of the top-4 sharpest tiles measures text crispness without blank-margin dilution.
    top_tiles = sorted(tile_vars, reverse=True)[:4]
    blur_score = float(np.mean(top_tiles)) if top_tiles else float(lap.var())
    glare_ratio = float(np.mean(gray >= 250))

    ok_encode, encoded = cv2.imencode(".jpg", enhanced, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    if not ok_encode:
        raise ImageDecodeError("Failed to encode preprocessed JPEG")

    h, w = enhanced.shape[:2]
    quality_ok = blur_score >= min_blur_score and glare_ratio < 0.35
    cleaned_bytes = encoded.tobytes()

    # Release large intermediate OpenCV/numpy buffers early for low-memory containers.
    del arr, decoded, warped, deskewed, enhanced, gray, lap, encoded
    gc.collect()

    return PreprocessedPageResult(
        page_index=page_index,
        cleaned_bytes=cleaned_bytes,
        width_px=w,
        height_px=h,
        blur_score=round(blur_score, 2),
        glare_ratio=round(glare_ratio, 4),
        quality_ok=quality_ok,
    )


def crop_bbox_region(image_bytes: bytes, bbox: BoundingBox2D, pad_px: int = 12) -> bytes:
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image is None:
        raise ImageDecodeError("Cannot decode image for crop")

    h, w = image.shape[:2]
    y1 = max(0, int((bbox.ymin / 1000.0) * h) - pad_px)
    x1 = max(0, int((bbox.xmin / 1000.0) * w) - pad_px)
    y2 = min(h, int((bbox.ymax / 1000.0) * h) + pad_px)
    x2 = min(w, int((bbox.xmax / 1000.0) * w) + pad_px)
    if y2 <= y1 or x2 <= x1:
        return image_bytes

    cropped = image[y1:y2, x1:x2]
    ok_encode, encoded = cv2.imencode(".jpg", cropped, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    if not ok_encode:
        return image_bytes
    return encoded.tobytes()
