import io
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from PIL import Image

from drone_swarm.cli import parser
from drone_swarm.io import MAX_IMAGE_BYTES
from drone_swarm.video import iter_mjpeg, record_stream, stream_boundary


def jpeg(size=(32, 24), color="green"):
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, "JPEG")
    return buffer.getvalue()


def part(data, index=0):
    return (
        b"\r\n--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
        + str(len(data)).encode()
        + b"\r\nX-Frame-Index: "
        + str(index).encode()
        + b"\r\nX-Frame-Ready-Uptime-Us: 123456\r\n\r\n"
        + data
    )


class Fragmented(io.BytesIO):
    def read(self, size=-1):
        return super().read(min(size, 7) if size >= 0 else 7)


def test_fragmented_mjpeg_preserves_jpeg_payload_and_camera_headers():
    frames = [jpeg(color="red"), jpeg(color="blue")]
    stream = Fragmented(
        b"".join(part(data, i) for i, data in enumerate(frames)) + b"\r\n--frame--\r\n"
    )
    results = list(
        iter_mjpeg(stream, stream_boundary('multipart/x-mixed-replace; boundary="frame"'))
    )
    assert [data for data, _ in results] == frames
    assert results[1][1]["x-frame-index"] == "1"


@pytest.mark.parametrize("content_type", ["image/jpeg", "text/html", "multipart/x-mixed-replace"])
def test_non_mjpeg_response_is_rejected(content_type):
    with pytest.raises(ValueError, match="boundary"):
        stream_boundary(content_type)


def test_oversized_frame_is_rejected_before_reading_body():
    stream = io.BytesIO(
        b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
        + str(MAX_IMAGE_BYTES + 1).encode()
        + b"\r\n\r\n"
    )
    with pytest.raises(ValueError, match="8 MiB"):
        list(iter_mjpeg(stream, b"--frame"))


def test_truncated_frame_is_not_saved_as_complete():
    with pytest.raises(EOFError, match="middle of a JPEG"):
        list(iter_mjpeg(io.BytesIO(part(jpeg())[:-5]), b"--frame"))


@pytest.fixture
def camera_url():
    servers = []

    def serve(body):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        servers.append((server, thread))
        return f"http://127.0.0.1:{server.server_port}/stream"

    yield serve
    for server, thread in servers:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.mark.video
def test_http_recording_writes_playable_video_exact_jpegs_and_honest_timestamps(
    tmp_path, camera_url
):
    cv2 = pytest.importorskip("cv2")
    frames = [jpeg(color=color) for color in ["red", "green", "blue"]]
    body = b"".join(part(data, i) for i, data in enumerate(frames)) + b"\r\n--frame--\r\n"
    directory, summary = record_stream(camera_url(body), tmp_path / "session", save_frames=True)
    assert summary["frames_written"] == 3
    assert summary["status"] == "stream_ended"
    assert summary["mode"] == "video_capture_only"
    records = [json.loads(line) for line in (directory / "frames.jsonl").read_text().splitlines()]
    assert [record["camera_frame_index"] for record in records] == [0, 1, 2]
    assert all(record["captured_at"] is None for record in records)
    assert all(record["received_at"].endswith("Z") for record in records)
    assert all(record["camera_frame_ready_uptime_us"] == 123456 for record in records)
    assert (directory / records[1]["original_jpeg"]).read_bytes() == frames[1]
    video = cv2.VideoCapture(str(directory / "video.avi"))
    try:
        decoded = []
        while True:
            ok, frame = video.read()
            if not ok:
                break
            decoded.append(frame)
        assert len(decoded) == 3
        assert decoded[0].shape == (24, 32, 3)
    finally:
        video.release()


@pytest.mark.video
def test_camera_disconnect_finalises_partial_video_and_reports_error(tmp_path, camera_url):
    cv2 = pytest.importorskip("cv2")
    target = tmp_path / "partial"
    with pytest.raises(OSError, match="Partial recording"):
        record_stream(camera_url(part(jpeg()) + part(jpeg())[:-5]), target)
    summary = json.loads((target / "session.json").read_text())
    assert summary["status"] == "interrupted"
    assert summary["frames_written"] == 1
    video = cv2.VideoCapture(str(target / "video.avi"))
    try:
        assert video.read()[0]
    finally:
        video.release()


@pytest.mark.video
def test_resolution_change_keeps_previous_video_frames(tmp_path, camera_url):
    pytest.importorskip("cv2")
    body = part(jpeg()) + part(jpeg(size=(64, 48))) + b"\r\n--frame--\r\n"
    target = tmp_path / "changed"
    with pytest.raises(OSError, match="resolution changed"):
        record_stream(camera_url(body), target)
    assert json.loads((target / "session.json").read_text())["frames_written"] == 1


def test_record_command_does_not_require_a_model():
    args = parser().parse_args(
        ["record", "--url", "http://192.168.1.50:81/stream", "--save-frames"]
    )
    assert args.command == "record"
    assert args.save_frames
    assert not hasattr(args, "weights")


@pytest.mark.parametrize("options", [{"seconds": -1}, {"fps": 0}, {"timeout": 0}])
def test_invalid_recording_options_do_not_create_output(tmp_path, options):
    target = tmp_path / "invalid"
    with pytest.raises(ValueError):
        record_stream("http://192.168.1.50:81/stream", target, **options)
    assert not target.exists()
