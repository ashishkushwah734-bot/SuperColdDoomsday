import io

import cv2
import numpy as np
import pytest
from backend.app.cv.preprocessor import ImageDecodeError, crop_bbox_region, preprocess_page_bytes
from backend.app.schemas.extraction import BoundingBox2D
from PIL import Image, ImageDraw


def test_clahe_enhances_faded_thermal_bill_and_crop_works():
    img = Image.new("RGB", (600, 800), (210, 210, 210))
    draw = ImageDraw.Draw(img)
    draw.text((40, 200), "CBC Haemoglobin 350.00", fill=(165, 165, 165))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)

    res = preprocess_page_bytes(buf.getvalue(), page_index=0, min_blur_score=10.0)
    assert res.width_px == 600
    assert res.height_px == 800
    assert res.quality_ok

    cropped = crop_bbox_region(
        res.cleaned_bytes, BoundingBox2D(ymin=180, xmin=30, ymax=280, xmax=500)
    )
    arr = np.frombuffer(cropped, dtype=np.uint8)
    decoded = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    assert decoded is not None and decoded.shape[0] < 800


def test_blurry_image_fails_quality_gate():
    blank = np.full((600, 800, 3), 230, dtype=np.uint8)
    _, encoded = cv2.imencode(".jpg", blank)
    res = preprocess_page_bytes(encoded.tobytes(), page_index=1, min_blur_score=80.0)
    assert res.blur_score < 80.0
    assert not res.quality_ok


def test_corrupt_bytes_raise_image_decode_error():
    with pytest.raises(ImageDecodeError):
        preprocess_page_bytes(b"not-a-valid-image", page_index=0)
