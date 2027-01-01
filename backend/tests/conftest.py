import io
from pathlib import Path

from PIL import Image, ImageDraw
import pytest

from backend.app.core.config import Settings
from backend.app.main import create_app


def make_synthetic_bill_jpeg(sharp: bool = True) -> bytes:
    img = Image.new("RGB", (720, 960), (242, 242, 242))
    draw = ImageDraw.Draw(img)
    draw.text((40, 35), "Patient: Synthetic Test  Mob: 9876543210", fill=(30, 30, 30))
    draw.line([(30, 150), (690, 150)], fill=(50, 50, 50), width=2)
    rows = [
        "1. ICU Bed Charges (3 Days)       3    5400.00   16200.00",
        "2. CBC Complete Blood Count       1     350.00     350.00",
        "3. Hemoglobin (Hb)                1     200.00     200.00",
        "4. CSSD Sterile Pack              2     450.00    1200.00",
        "5. DES Coronary Stent             1   65000.00   65000.00",
    ]
    y = 200
    for row in rows:
        draw.text((40, y), row, fill=(15, 15, 15))
        y += 65
    if not sharp:
        img = img.resize((90, 120)).resize((720, 960))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    db_file = tmp_path / "test_medrecon.db"
    return Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{db_file.as_posix()}",
        queue_backend="memory",
        storage_backend="local_memory",
        extraction_provider="replay",
        rate_limit_per_ip_per_min=200,
        rate_limit_upload_per_min=50,
        min_ocr_blur_laplacian_score=10.0,
    )


@pytest.fixture
def test_app(test_settings: Settings):
    return create_app(test_settings)
