import hashlib
import io
import json

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from drone_swarm.io import normalize_timestamp, process_frame
from drone_swarm.server import create_app


def test_capture_preserves_original_and_does_not_invent_predictions(tmp_path, image_bytes):
    result, directory = process_frame(image_bytes, tmp_path, device_id="camera-1")
    assert (directory / "source.bin").read_bytes() == image_bytes
    assert result["source_sha256"] == hashlib.sha256(image_bytes).hexdigest()
    assert result["mode"] == "capture_only" and result["detections"] is None
    assert result["captured_at"] is None and result["received_at"].endswith("Z")
    assert json.loads((directory / "result.json").read_text()) == result


def test_orientation_and_capture_time_are_normalized(tmp_path):
    image = Image.new("RGB", (20, 10))
    exif = image.getexif()
    exif[274] = 6
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", exif=exif)
    result, _ = process_frame(buffer.getvalue(), tmp_path, captured_at="2026-12-09T09:00:00+05:30")
    assert (result["width"], result["height"]) == (10, 20)
    assert result["captured_at"] == "2026-12-09T03:30:00Z"
    with pytest.raises(ValueError, match="timezone"):
        normalize_timestamp("2026-12-09T09:00:00")


def test_http_upload_recent_and_image_round_trip(tmp_path, image_bytes):
    client = TestClient(create_app(tmp_path))
    response = client.post(
        "/frames",
        content=image_bytes,
        headers={"X-Device-ID": "c3-test", "Content-Type": "image/png"},
    )
    assert response.status_code == 201
    frame = response.json()
    assert client.get("/health").json()["mode"] == "capture_only"
    assert client.get("/recent").json() == [frame]
    displayed = client.get(f"/image/c3-test/{frame['frame_id']}")
    assert displayed.status_code == 200 and displayed.headers["content-type"] == "image/jpeg"
    assert "Recent camera captures" in client.get("/").text


@pytest.mark.parametrize(
    "headers,body,status",
    [
        ({"X-Device-ID": "../escape"}, b"anything", 422),
        ({"X-Captured-At": "2026-12-09"}, b"anything", 422),
        ({}, b"corrupt image", 422),
        ({}, b"", 422),
        ({}, b"x" * (8 * 1024 * 1024 + 1), 413),
    ],
)
def test_http_rejects_invalid_uploads_without_saving(tmp_path, headers, body, status):
    client = TestClient(create_app(tmp_path))
    assert client.post("/frames", content=body, headers=headers).status_code == status
    assert list(tmp_path.iterdir()) == []


def test_no_detections_is_distinct_from_no_inference(tmp_path, image_bytes):
    class EmptyDetector:
        """Test double exercises plumbing only, never a performance claim."""

        def predict(self, image):
            return {
                "model": {"test_double": True},
                "detections": [],
                "inference_ms": 1,
                "annotated": image,
            }

    result, directory = process_frame(image_bytes, tmp_path, detector=EmptyDetector())
    assert result["mode"] == "inference" and result["detections"] == []
    assert (directory / "annotated.jpg").exists()
