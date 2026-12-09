"""Image decoding and timestamped result storage shared by CLI and HTTP capture."""

import hashlib
import io
import json
import re
import uuid
import warnings
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def normalize_timestamp(value):
    if value is None:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError) as exc:
        raise ValueError("Capture time must be an ISO 8601 timestamp with a timezone.") from exc
    if parsed.utcoffset() is None:
        raise ValueError("Capture time needs a timezone; use a trailing Z for UTC.")
    return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def validate_device_id(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value):
        raise ValueError("Device ID must be 1–64 letters, digits, underscores or hyphens.")
    return value


def decode_image(data):
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise ValueError("Image must be between 1 byte and 8 MiB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as source:
                if source.width * source.height > MAX_IMAGE_PIXELS:
                    raise ValueError("Image exceeds the 20 megapixel limit.")
                if getattr(source, "n_frames", 1) != 1:
                    raise ValueError("Send a single image, rather than an animation.")
                return ImageOps.exif_transpose(source).convert("RGB")
    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        raise ValueError("Image could not be decoded.") from exc


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def process_frame(
    data, output_root, *, device_id="local", captured_at=None, detector=None, source_name=None
):
    """Capture-only records have detections=null; inference may produce an empty list."""
    validate_device_id(device_id)
    captured_at = normalize_timestamp(captured_at)
    received_at = utc_now()
    image = decode_image(data)
    prediction = detector.predict(image) if detector is not None else None
    frame_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ_") + uuid.uuid4().hex[:8]
    directory = Path(output_root) / device_id / frame_id
    directory.mkdir(parents=True, exist_ok=False)
    # Preserve camera bytes for reproducibility. All viewer images use normalized orientation.
    (directory / "source.bin").write_bytes(data)
    image.save(directory / "image.jpg", quality=95)
    result = {
        "schema_version": 1,
        "frame_id": frame_id,
        "device_id": device_id,
        "captured_at": captured_at,
        "received_at": received_at,
        "source_name": source_name,
        "source_sha256": hashlib.sha256(data).hexdigest(),
        "width": image.width,
        "height": image.height,
        "mode": "inference" if prediction is not None else "capture_only",
        "model": prediction["model"] if prediction is not None else None,
        "inference_ms": prediction["inference_ms"] if prediction is not None else None,
        "detections": prediction["detections"] if prediction is not None else None,
    }
    if prediction is not None:
        prediction["annotated"].save(directory / "annotated.jpg", quality=95)
    write_json(directory / "result.json", result)
    return result, directory
