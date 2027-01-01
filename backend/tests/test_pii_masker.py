import cv2
import numpy as np
from backend.app.cv.pii_masker import mask_header_pii
from backend.app.schemas.extraction import BoundingBox2D


def test_header_pii_masking_blacks_out_top_strip_and_preserves_body():
    canvas = np.full((1000, 800, 3), 255, dtype=np.uint8)
    cv2.putText(
        canvas, "Patient Name: Rahul", (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (20, 20, 20), 2
    )
    cv2.putText(
        canvas, "Item 1: ICU Bed 5400", (30, 500), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (20, 20, 20), 2
    )
    _, encoded = cv2.imencode(".jpg", canvas, [int(cv2.IMWRITE_JPEG_QUALITY), 95])

    masked_bytes, meta = mask_header_pii(
        encoded.tobytes(),
        enable_masking=True,
        client_boxes=[BoundingBox2D(ymin=800, xmin=100, ymax=850, xmax=400)],
    )
    assert meta.masking_applied
    assert meta.boxes_masked_count == 2

    decoded = cv2.imdecode(np.frombuffer(masked_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    assert decoded is not None
    # Top-left header region must be blacked out.
    assert float(decoded[20:80, 20:200].mean()) < 15.0
    # Lower bill table region stays light.
    assert float(decoded[450:550, 20:400].mean()) > 200.0
