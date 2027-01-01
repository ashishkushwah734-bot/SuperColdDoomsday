from dataclasses import dataclass

import cv2
import numpy as np
from backend.app.schemas.extraction import BoundingBox2D


@dataclass(frozen=True)
class MaskingAuditMeta:
    masking_applied: bool
    boxes_masked_count: int


def mask_header_pii(
    image_bytes: bytes,
    enable_masking: bool = True,
    client_boxes: list[BoundingBox2D] | None = None,
    header_fraction: float = 0.14,
) -> tuple[bytes, MaskingAuditMeta]:
    if not enable_masking and not client_boxes:
        return image_bytes, MaskingAuditMeta(masking_applied=False, boxes_masked_count=0)

    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return image_bytes, MaskingAuditMeta(masking_applied=False, boxes_masked_count=0)

    h, w = img.shape[:2]
    boxes_masked = 0

    if enable_masking:
        # Mask left-center top patient identifier strip while preserving right-hand invoice dates/bill numbers.
        y_end = max(1, min(h, int(h * header_fraction)))
        x_end = max(1, min(w, int(w * 0.65)))
        cv2.rectangle(img, (0, 0), (x_end, y_end), (0, 0, 0), thickness=-1)
        boxes_masked += 1

    if client_boxes:
        for box in client_boxes:
            y1 = max(0, min(h - 1, int((box.ymin / 1000.0) * h)))
            x1 = max(0, min(w - 1, int((box.xmin / 1000.0) * w)))
            y2 = max(y1 + 1, min(h, int((box.ymax / 1000.0) * h)))
            x2 = max(x1 + 1, min(w, int((box.xmax / 1000.0) * w)))
            cv2.rectangle(img, (x1, y1), (x2, y2), (0, 0, 0), thickness=-1)
            boxes_masked += 1

    ok, encoded = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    if not ok:
        return image_bytes, MaskingAuditMeta(masking_applied=False, boxes_masked_count=0)
    return encoded.tobytes(), MaskingAuditMeta(
        masking_applied=True, boxes_masked_count=boxes_masked
    )
