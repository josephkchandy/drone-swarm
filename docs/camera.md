# Camera capture contract

The ground station accepts images independently of camera hardware. C3/S3 identify
the processor, not the camera sensor. No camera firmware is included until the
board and sensor are identified.

## Local test without camera hardware

Start `swarm serve`, then run (Windows uses `curl.exe`):

```powershell
curl.exe -X POST http://127.0.0.1:8000/frames -H "Content-Type: image/jpeg" -H "X-Device-ID: desk-test" --data-binary "@photo.jpg"
```

Open http://127.0.0.1:8000 to view the capture. Add `--weights path/to/best.pt` to
`swarm serve` to enable inference. Each upload is processed once; there is no
background inference queue or live-video decoding in this version. A periodic
still-image sender is the first hardware integration target.

## Request and response

| Field | Meaning |
| --- | --- |
| Method/path | `POST /frames` |
| Body | Raw encoded image, not multipart form-data or base64 JSON |
| `X-Device-ID` | 1–64 ASCII letters/digits/underscores/hyphens; first character alphanumeric |
| `X-Captured-At` | Optional ISO 8601 time with timezone, e.g. `2026-12-09T09:00:00+05:30` |
| Maximum image | 8 MiB encoded, 20 megapixels decoded, one still frame |
| Success | HTTP 201 and frame result JSON |
| Invalid image/metadata | HTTP 422 |
| Oversized body | HTTP 413 |

`captured_at` is supplied by the camera and normalized to UTC. If the camera has
no synchronized clock, omit it; the value stays null. `received_at` always records
the laptop's UTC receipt time and is never substituted for an unknown capture time.
Inference latency measures the model call and result extraction, not the entire
camera/network/display delay. GPS and drone pose are not present in this contract;
geographic risk mapping requires those or an explicitly calibrated local map.

Capture-only results use `mode: "capture_only"`, `model: null`, `detections: null`.
Actual inference uses `mode: "inference"`; an empty detections array means the
model ran and returned no boxes at the configured threshold. `xyxy` coordinates
refer to the decoded, EXIF-normalized image in pixels.

## Hardware decision still needed

Espressif's C3 camera path supports SPI cameras. The parallel OV2640 module used
on conventional ESP32-CAM boards is not a direct drop-in for the standard C3
driver. An SPI camera/bridge may be possible, depending on the actual board.
S3 supports parallel capture and the standard `esp32-camera` driver. Confirm
camera connector/pinout, sensor and available PSRAM on the actual board.

References: [supported interfaces](https://github.com/espressif/esp-video-components/blob/master/esp_cam_sensor/README.md),
[camera driver](https://github.com/espressif/esp32-camera).
