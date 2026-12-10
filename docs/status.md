# Implementation status — 10 December 2026

## Camera capture milestone — 10 December 2026

The team confirmed AI-Thinker ESP32-CAM/OV2640 with an ESP32-CAM-MB shield;
the separate S3 is assigned to drone control. Added camera-only Wi-Fi MJPEG
firmware, a snapshot/viewer/status page and `swarm record` for AVI recording,
per-frame receive timestamps and optional original JPEG files. No ML is run.

Recorder and existing core checks: **38 passed, 1 skipped**. Tests include a real
local HTTP MJPEG source, AVI decode/playback, untouched JPEG retention, malformed
stream rejection, resolution changes and partial-video finalisation on disconnect.
The skipped module requires optional vision dependencies. The full camera/network
firmware compiled successfully at **10:25 AM IST on 10 December 2026**, with
Arduino-ESP32 **4.0.0**, target `esp32:esp32:esp32cam` and dummy build credentials.
Program storage: 1,095,755 bytes; static globals: 60,612 bytes. Runtime camera/PSRAM
allocation has not been checked on a physical board. No flight or image-quality
validation has been performed. See the [camera guide](../firmware/esp32_cam_video/README.md).

## Earlier ground-station checks — 9 December 2026

- `ruff check src tests`: passed.
- `pytest -q`: **28 passed**, including real CPU forward/backward and custom
  checkpoint reload/inference tests. No GPU was used.
- One complete training epoch for **each** architecture on a diagnostic fixture:
  4 training images, 2 validation images and 2 test images at 64 × 64 pixels.
- Both smoke checkpoints saved, reloaded through the normal detector, generated
  annotated images and completed the held-out evaluation command.
- Both arms recorded the same dataset fingerprint.
- HTTP upload, recent-results retrieval and image-display responses were tested
  with the application test client, including malformed/oversized input rejection.

The fixture images and targets are synthetic diagnostics. **These runs provide
no evidence of breeding-site detection accuracy or a benefit from DCCSP.** They
are kept out of Git, together with the diagnostic model weights and output images.
The receipt in [verification.json](verification.json) records the execution checks.

Runtime used: Python 3.12.16, Ultralytics 8.3.168, PyTorch 2.15.0+cpu,
torchvision 0.29.2+cpu, Pillow 13.0.0. GPU/Windows execution still needs to be
checked on the team's actual laptop. The source uses Windows-compatible paths
and an explicit CLI entry point for training.

## Ready for local use

- `swarm capture` and the web receiver can run without any trained weights.
- `swarm predict` and `swarm serve --weights ...` load an existing trusted checkpoint.
- `swarm audit` accepts an extracted YOLO detection export.
- `swarm download` has a version-specific source config and a hidden credential prompt.
- `swarm train` and `swarm evaluate` record dataset/model provenance and timestamps.

## Remaining project work

1. Dataset retrieval and the raw audit are complete. See the [actual export audit](audits/mosquito-v1.md). The export has duplicate overlap, annotation conflicts and six polygon-containing label files, so full project-data training remains blocked pending a revised dataset.
2. Review coverage, exact and near duplicates, class definitions and scene groups;
   then create the training-ready dataset revision.
3. Run baseline and DCCSP training on that revision, evaluate both, and choose
   the deployment model from measured results. The older checkpoints were not
   recovered or silently reused.
4. Flash and bench-test the new AI-Thinker camera firmware; verify real LAN video
   transfer, image quality and latency. No physical ESP32 capture was tested.
5. Collect an independent camera-domain pilot and test set before field claims.
6. Integrate mission planning, swarm coordination, pose/location metadata and
   spatial risk mapping in later milestones.

