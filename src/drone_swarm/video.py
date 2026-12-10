"""Record an HTTP MJPEG camera to AVI plus per-frame receive timestamps, without ML."""

import http.client
import json
import math
import time
import uuid
from email.message import Message
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import numpy as np

from .io import MAX_IMAGE_BYTES, decode_image, utc_now, validate_device_id, write_json

HEADER_LIMIT = 16 * 1024


def stream_boundary(content_type):
    message = Message()
    message["content-type"] = content_type
    boundary = message.get_param("boundary")
    if message.get_content_type() != "multipart/x-mixed-replace" or not boundary:
        raise ValueError("Camera must return multipart/x-mixed-replace with a boundary.")
    try:
        encoded = boundary.encode("ascii")
    except UnicodeEncodeError as exc:
        raise ValueError("Camera returned a non-ASCII stream boundary.") from exc
    if not 1 <= len(encoded) <= 70 or b"\r" in encoded or b"\n" in encoded:
        raise ValueError("Camera returned an invalid stream boundary.")
    return b"--" + encoded


def read_exact(stream, size):
    chunks = bytearray()
    while len(chunks) < size:
        chunk = stream.read(size - len(chunks))
        if not chunk:
            raise EOFError("Camera disconnected in the middle of a JPEG frame.")
        chunks.extend(chunk)
    return bytes(chunks)


def iter_mjpeg(stream, boundary):
    """Length-delimited parts avoid confusing JPEG payload bytes with MIME boundaries."""
    while True:
        consumed = 0
        while True:
            line = stream.readline(HEADER_LIMIT + 1)
            if not line:
                raise EOFError("Camera stream disconnected.")
            consumed += len(line)
            if consumed > HEADER_LIMIT:
                raise ValueError("Camera stream preamble or boundary is too long.")
            if line.rstrip(b"\r\n") == boundary + b"--":
                return
            if line.rstrip(b"\r\n") == boundary:
                break
        headers = {}
        consumed = 0
        while True:
            line = stream.readline(HEADER_LIMIT + 1)
            if not line:
                raise EOFError("Camera disconnected in the middle of frame headers.")
            consumed += len(line)
            if consumed > HEADER_LIMIT:
                raise ValueError("Camera frame headers are too long.")
            if line in {b"\r\n", b"\n"}:
                break
            name, separator, value = line.partition(b":")
            if not separator:
                raise ValueError("Camera returned a malformed frame header.")
            name = name.decode("ascii").strip().lower()
            if name in headers:
                raise ValueError("Camera returned a duplicate frame header.")
            headers[name] = value.decode("ascii").strip()
        if headers.get("content-type", "").lower() != "image/jpeg":
            raise ValueError("Camera stream must contain JPEG frames.")
        try:
            size = int(headers["content-length"])
        except (KeyError, ValueError) as exc:
            raise ValueError("Camera frame is missing a valid Content-Length.") from exc
        if not 0 < size <= MAX_IMAGE_BYTES:
            raise ValueError("Camera frame exceeds the 8 MiB limit or is empty.")
        yield read_exact(stream, size), headers


def optional_counter(headers, name):
    value = headers.get(name)
    if value is None:
        return None
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ValueError(f"Invalid camera counter: {name}.") from exc
    if parsed < 0:
        raise ValueError(f"Invalid camera counter: {name}.")
    return parsed


def record_stream(
    url, output=None, *, device_id="esp32-cam-1", seconds=60, fps=8, timeout=5, save_frames=False
):
    """Keep partial recordings on disconnect/errors; never invent camera UTC timestamps."""
    validate_device_id(device_id)
    address = urlsplit(url)
    if address.scheme not in {"http", "https"} or not address.hostname:
        raise ValueError("Provide an HTTP(S) MJPEG stream URL, e.g. http://192.168.1.50:81/stream.")
    if address.username is not None or address.password is not None:
        raise ValueError("Credentials in the camera URL are not supported.")
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError("Recording seconds must be non-negative; 0 records until Ctrl+C.")
    if not math.isfinite(fps) or not 1 <= fps <= 60:
        raise ValueError("Playback FPS must be between 1 and 60.")
    if not math.isfinite(timeout) or not 0 < timeout <= 60:
        raise ValueError("Network timeout must be greater than 0 and at most 60 seconds.")
    import cv2

    if output is None:
        name = utc_now().replace(":", "").replace("-", "").replace(".", "")
        output = Path("runs/video") / f"{name}_{uuid.uuid4().hex[:8]}"
    directory = Path(output)
    directory.mkdir(parents=True, exist_ok=False)
    if save_frames:
        (directory / "frames").mkdir()
    summary = {
        "schema_version": 1,
        "device_id": device_id,
        "source_url": url,
        "started_at": utc_now(),
        "finished_at": None,
        "status": "recording",
        "mode": "video_capture_only",
        "requested_seconds": seconds,
        "playback_fps": fps,
        "codec": "MJPG",
        "frames_written": 0,
        "width": None,
        "height": None,
        "original_jpegs_saved": bool(save_frames),
        "timing_note": "AVI uses fixed playback FPS; frames.jsonl contains laptop receive times.",
        "camera_clock_note": "Frame-ready uptime is not UTC, exposure time or geographic position.",
    }
    write_json(directory / "session.json", summary)
    writer = None
    started = time.monotonic()
    first_frame_elapsed = None
    last_frame_elapsed = None
    try:
        request = Request(url, headers={"Accept": "multipart/x-mixed-replace"})
        with (
            urlopen(request, timeout=timeout) as response,
            (directory / "frames.jsonl").open("x", encoding="utf-8") as metadata,
        ):
            boundary = stream_boundary(response.headers.get("Content-Type", ""))
            for jpeg, headers in iter_mjpeg(response, boundary):
                received_at = utc_now()
                elapsed = time.monotonic() - started
                if seconds and elapsed >= seconds:
                    summary["status"] = "completed"
                    break
                image = decode_image(jpeg)
                bgr = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
                height, width = bgr.shape[:2]
                if writer is None:
                    writer = cv2.VideoWriter(
                        str(directory / "video.avi"),
                        cv2.VideoWriter_fourcc(*"MJPG"),
                        fps,
                        (width, height),
                    )
                    if not writer.isOpened():
                        raise OSError("Could not open the MJPG AVI writer. Check the video extra.")
                    summary.update(width=width, height=height)
                    first_frame_elapsed = elapsed
                elif (width, height) != (summary["width"], summary["height"]):
                    raise ValueError(
                        "Camera resolution changed mid-recording. Start a new session."
                    )
                index = summary["frames_written"]
                frame_name = f"frames/{index:08d}.jpg" if save_frames else None
                record = {
                    "frame_index": index,
                    "device_id": device_id,
                    "received_at": received_at,
                    "receive_elapsed_seconds": round(elapsed, 6),
                    "camera_frame_index": optional_counter(headers, "x-frame-index"),
                    "camera_frame_ready_uptime_us": optional_counter(
                        headers, "x-frame-ready-uptime-us"
                    ),
                    "captured_at": None,
                    "jpeg_bytes": len(jpeg),
                    "original_jpeg": frame_name,
                }
                if frame_name:
                    (directory / frame_name).write_bytes(jpeg)
                writer.write(bgr)
                metadata.write(json.dumps(record, allow_nan=False) + "\n")
                metadata.flush()
                summary["frames_written"] += 1
                last_frame_elapsed = elapsed
            else:
                summary["status"] = "stream_ended"
        if summary["frames_written"] == 0:
            raise OSError("No frames were recorded. Check the stream URL and duration.")
    except KeyboardInterrupt:
        summary["status"] = "stopped_by_user"
    except (OSError, ValueError, EOFError, http.client.HTTPException) as exc:
        summary["status"] = "interrupted"
        summary["error"] = str(exc)
        raise OSError(f"{exc} Partial recording and metadata: {directory}") from exc
    finally:
        if writer is not None:
            writer.release()
        summary["finished_at"] = utc_now()
        summary["elapsed_seconds"] = round(time.monotonic() - started, 6)
        interval = (
            last_frame_elapsed - first_frame_elapsed
            if first_frame_elapsed is not None and last_frame_elapsed is not None
            else 0
        )
        summary["observed_receive_fps"] = (
            round((summary["frames_written"] - 1) / interval, 3) if interval > 0 else None
        )
        write_json(directory / "session.json", summary)
    return directory, summary
