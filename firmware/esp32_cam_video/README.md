# ESP32-CAM video capture — AI-Thinker + ESP32-CAM-MB

Hardware confirmed by Joseph on **10 December 2026**: AI-Thinker ESP32-CAM,
OV2640 camera and ESP32-CAM-MB USB programming shield. The separate ESP32-S3 is
for drone control. This firmware does not drive motors or run an ML model.

The camera supplies an HTTP MJPEG stream over Wi-Fi. The MB shield supplies USB
programming and power; this firmware does not make it a USB webcam. Recording
runs on the laptop. A microSD card is not needed for this version.

## 1. Configure and upload

1. Install Arduino IDE and Espressif's **esp32** board package, version **4.0.0**.
   If needed, add this official Boards Manager URL in Preferences:
   `https://espressif.github.io/arduino-esp32/package_esp32_index.json`.
2. Open `esp32_cam_video.ino` from this directory.
3. Copy `config.example.h` to `config.h` in the same directory. Enter the name and
   password of your **2.4 GHz Wi-Fi**. Use the same network on the laptop. The real
   credentials file is ignored by Git; only the example should be shared.
4. Select **AI Thinker ESP32-CAM** under the ESP32 boards menu, and select the USB
   shield's COM port. Start with upload speed **115200**. Keep PSRAM enabled when
   the board menu exposes that option. Do not select ESP32-S3.
5. Seat the camera board correctly on the MB shield and connect a USB data cable.
   Upload the sketch. If it remains at `Connecting...`, hold **IO0/BOOT**, press
   and release **RST**, and release IO0 once uploading starts. Shields differ in
   their automatic reset circuit. After upload, release BOOT/remove any IO0-GND
   programming jumper and press RST to run normally.
6. Open Serial Monitor at **115200 baud** and reset the board. It prints its
   camera-page and stream URLs after connecting to Wi-Fi.

The starting setting is **640 × 480 JPEG, quality 12, at most 8 FPS**. Actual FPS
depends on camera exposure, lighting, Wi-Fi and the receiving laptop. If PSRAM is
not detected, the firmware falls back to 320 × 240. `CAMERA_FRAME_SIZE`, quality,
target FPS and image orientation can be changed in `config.h` and re-uploaded.

## 2. Check the live camera

Use the actual address printed by Serial Monitor. For example:

| URL | Purpose |
| --- | --- |
| `http://192.168.1.50/` | Camera page with Start/Stop preview buttons |
| `http://192.168.1.50/capture` | One JPEG still image |
| `http://192.168.1.50/status` | Camera, PSRAM, target FPS and Wi-Fi status |
| `http://192.168.1.50:81/stream` | MJPEG video stream for the laptop recorder |

Use **one stream consumer at a time**. Stop the browser preview before recording
on the laptop. The still-image/status server uses port 80, while video uses port
81. The video contains no audio. This is a local-network camera with no login;
keep it on your test network rather than exposing it to the Internet.

The firmware reconnects to Wi-Fi after a drop. The laptop recorder preserves the
partial file and stops on a disconnect; start another recording after the camera
reconnects. Check Serial Monitor if the camera's DHCP address changes.

## 3. Record video on the laptop

From the repository root in your Python environment:

```powershell
python -m pip install -e ".[video]"
swarm record --url http://192.168.1.50:81/stream --seconds 60 --output runs/video-test-01 --save-frames
```

Replace the example address with the camera's address. The output directory must
be new, so an earlier recording is never overwritten. This command does not need
`swarm serve`, model weights, PyTorch, Roboflow or the frontend.

For a longer recording, change `--seconds`. Use `--seconds 0` to record until
Ctrl+C. Leave out `--save-frames` if you only need the video and timestamp records.

Each recording contains:

| File | Contents |
| --- | --- |
| `video.avi` | MJPEG video, playable with a player supporting MJPEG AVI |
| `frames.jsonl` | One record per saved video frame, including receive time |
| `session.json` | Resolution, frame count, timing, source, settings and outcome |
| `frames/00000000.jpg`, etc. | Original untouched JPEG frames, with `--save-frames` |

The AVI uses a fixed playback rate (`--fps 8` by default). It does **not** prove
that the camera captured at 8 FPS. Network delays may make playback duration
differ from wall-clock recording duration. Use `frames.jsonl` for actual laptop
receive timing and `observed_receive_fps` for the observed reception rate. The
camera reports frame-ready uptime, not a synchronized exposure timestamp;
`captured_at` remains null. No GPS, detection or risk labels are fabricated.

Ctrl+C finalises the AVI. A dropped connection or bad frame also finalises what
has already been written and reports the partial recording directory. A network
read can take up to the configured timeout before stopping. Do not force-kill
the recorder if you want the AVI index to be written cleanly.

## 4. First bench test

1. View the preview and confirm that the image is upright and in focus.
2. Stop preview, then record a short clip on the laptop.
3. Play `video.avi` and check that `session.json` reports nonzero frames.
4. Try different lighting, distances and camera angles. Record negative scenes
   as well as containers/water-related scenes for later evaluation.

Dataset preparation and model inference will be a later step. This milestone is
camera capture and footage collection, independent of the S3 flight controller.

## Troubleshooting

- **No COM port:** check the USB data cable and the driver matching the USB-serial
  chip actually fitted to the MB shield.
- **Camera initialisation error:** confirm AI-Thinker board selection, reseat the
  camera ribbon with power disconnected, and check the power supply/cable.
- **Brownout/reboots:** use reliable USB power and a short cable. The firmware
  keeps the flash LED off and does not disable brownout protection.
- **No Wi-Fi/IP:** verify the SSID/password, 2.4 GHz band, signal and hotspot/router
  client-isolation settings. A 5 GHz-only network will not work with this board.
- **Preview works but recording hangs:** stop preview and close other stream
  viewers first. Check that the recorder URL includes `:81/stream`.
- **Low frame rate:** improve lighting and signal, try QVGA, or increase the JPEG
  quality number to reduce bandwidth. The configured target is only an upper limit.

## Build check

```sh
arduino-cli core update-index --additional-urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli core install esp32:esp32@4.0.0 --additional-urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli compile --fqbn esp32:esp32:esp32cam firmware/esp32_cam_video
```

Compiling without `config.h` uses the credential placeholders in the example.
Such a build will print setup instructions rather than connect to Wi-Fi.
CI compiles with dummy test credentials to keep the full camera/network path in
the linked firmware. These are not credentials for an actual network.
The full sketch compiled successfully with Arduino-ESP32 4.0.0 for
`esp32:esp32:esp32cam` on 10 December 2026. The recorder/core suite passed 38 tests
(one optional vision module skipped). Physical camera capture still needs
verification on the team's board.

## Sources

- [Espressif Arduino-ESP32 installation](https://docs.espressif.com/projects/arduino-esp32/en/latest/installing.html).
- [Espressif CameraWebServer, pinned to 4.0.0](https://github.com/espressif/arduino-esp32/tree/4.0.0/libraries/ESP32/examples/Camera/CameraWebServer): camera API, AI-Thinker pin mapping and multipart streaming pattern.
- The upstream CameraWebServer example is Apache-2.0 licensed; its license is
  preserved in `UPSTREAM_LICENSE.txt`. The application contains no upstream web UI.
