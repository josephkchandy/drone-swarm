# Drone Swarm ground station

Initial software for a centralized UAV swarm that identifies **potential mosquito
breeding sites**. The laptop handles detection; camera nodes supply images.

This first version includes a YOLO dataset auditor, local image capture/inference,
a camera upload API with a recent-images viewer, and reproducible YOLOv9t versus
experimental DCCSP training/evaluation commands. Mission planning, flight control,
swarm coordination and geographic risk mapping are later integration milestones.

## Install

Use Python 3.10–3.12. From the repository root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[vision,web,data,dev]"
swarm --help
```

On Linux/macOS activate with `source .venv/bin/activate`. For a CUDA GPU, install
the appropriate PyTorch build using [PyTorch's installer](https://pytorch.org/get-started/locally/)
before installing the vision extra. Use `--device 0` for the first CUDA GPU;
commands default to CPU. Dataset auditing and capture do not need PyTorch:
`python -m pip install -e ".[web,dev]"` is enough for those features.

## ESP32-CAM video capture (no ML required)

The camera hardware is **AI-Thinker ESP32-CAM + OV2640 + ESP32-CAM-MB shield**.
The separate ESP32-S3 handles drone control. Flash the camera using the
[firmware setup guide](firmware/esp32_cam_video/README.md), then record its Wi-Fi
MJPEG stream on the laptop:

```powershell
python -m pip install -e ".[video]"
swarm record --url http://CAMERA_IP:81/stream --seconds 60 --save-frames
```

Replace `CAMERA_IP` with the address shown by the camera's Serial Monitor.
Recordings include `video.avi`, per-frame timestamps and session metadata; the
optional original JPEGs can be used later for ML. The browser stream and recorder
use one connection at a time. No trained model is needed to collect footage.

## 1. Get and audit the initial dataset

The initial source is [Roboflow Mosquito Breeding Grounds, version 1](https://universe.roboflow.com/thesis-kjmym/mosquito-breeding-grounds/dataset/1),
the same selection used in the earlier notebook. Published counts are **455 train,
36 validation and 20 test images**; the actual export must be audited. The publisher
lists CC BY 4.0. Keep its attribution/provenance with any derived data.

Download a YOLO-format ZIP from that page and extract it to `data/mosquito-v1/`.
Alternatively run the downloader; it requests a Roboflow key through a hidden
terminal prompt, or reads `ROBOFLOW_API_KEY` from the local environment:

```powershell
swarm download --destination data/mosquito-v1
swarm audit data/mosquito-v1/data.yaml --output runs/mosquito-v1-audit.json
```

The auditor checks image decoding, label pairing, class IDs, box bounds, exact
pixel duplicates across splits, sparse classes and absent evaluation classes. It
also lists perceptually similar image candidates (up to 3000 informative images);
review these manually and keep related video frames/scenes together. It does not
modify the source dataset. Missing labels fail validation; verified background
images need empty label files. The source YAML's `download` hook is never executed.

An audit marked `ok` means structural checks passed. It does **not** establish
adequate class coverage or independent scenes. Two classes in the saved earlier
run had only one training object each. See [dataset decisions](docs/datasets.md).

## 2. Test image capture before training

```powershell
swarm capture path/to/photo.jpg --device-id desk-test
swarm serve
```

Open **http://127.0.0.1:8000**. This shows recent captures with local display times.
Without weights, records explicitly say `capture_only` and `detections` is `null`.
This checks the software pipeline without presenting invented detections.

## 3. Train baseline and DCCSP experiments

Begin with one-epoch integration checks using new output directories:

```powershell
swarm train data/mosquito-v1/data.yaml --architecture baseline --output runs/baseline-smoke --smoke --device 0
swarm train data/mosquito-v1/data.yaml --architecture dccsp --output runs/dccsp-smoke --smoke --device 0
```

Training is blocked by malformed labels or exact overlap across splits. It also
requires at least 20 training objects per class and validation examples of every
class. This is a project heuristic, not a claim of
statistical sufficiency. For the original sparse dataset, `--allow-sparse` explicitly
permits an exploratory run; it never bypasses structural/leakage errors. Review
similar-image warnings and class definitions before using this override.

After smoke checks and dataset review:

```powershell
swarm train data/mosquito-v1/data.yaml --architecture baseline --output runs/baseline-60 --device 0
swarm train data/mosquito-v1/data.yaml --architecture dccsp --output runs/dccsp-60 --device 0
```

Both use YOLOv9t, 60 epochs, 640-pixel inputs, batch 8, seed 42, SGD, and random
initialization with the same training settings. The DCCSP arm adds residual,
multi-dilated feature refinements after the last two RepNCSPELAN4 backbone stages.
This is a **practical adaptation**, not a reproduction of the paper's complete
MultiDCCSP-YOLO network or the original YOLOv9 dual-branch PGI trainer. One seed is
an exploratory comparison; repeat with shared seeds before claiming a reliable gain.

Each experiment saves an audit, image/label fingerprint, normalized dataset YAML,
hyperparameters, package versions, training status and checkpoints. A smoke run
is labeled `smoke_only`; its metrics are not project performance results.

## 4. Predict and evaluate

```powershell
swarm predict path/to/photos --weights runs/dccsp-60/train/weights/best.pt --device 0
swarm evaluate data/mosquito-v1/data.yaml --weights runs/dccsp-60/train/weights/best.pt --output runs/dccsp-test --device 0
```

Prediction saves the original bytes, normalized image, annotated image and JSON
for each frame. JSON includes class names, confidence, pixel `xyxy` boxes, model
hash, image dimensions, inference latency, device ID and timestamps. Load only
trusted `.pt` files. Fresh checkpoints refer to the importable `drone_swarm.dccsp`
module; older notebook checkpoints referring to `dccsp_v9` require their original
module and are not automatically migrated here.

Evaluation defaults to the test split and rejects mismatched checkpoint class
names/order. Use validation for tuning; reserve test data for final comparison.
Confidence scores are model confidence, not a probability of mosquito breeding.

## 5. Receive camera images

```powershell
swarm serve --weights runs/dccsp-60/train/weights/best.pt --host 0.0.0.0 --device 0
```

Send a JPEG/PNG as the raw body of `POST /frames`, with `X-Device-ID: camera-1` and
optional `X-Captured-At: 2026-12-09T03:30:00Z`. The endpoint returns the result JSON;
the viewer displays annotated frames. [Camera integration details](docs/camera.md)
include a test request and timestamp rules.

The server is intended for a trusted local demonstration network and has no
account/login layer. The default bind is loopback. Keep any LAN-bound instance on
that local network. C3 camera compatibility remains unconfirmed; a specific camera
module is required before firmware/pin assignments can be written. An S3 camera
board can use the same HTTP contract with its own capture driver.

## Verify development changes

```powershell
python -m pip install -e ".[web,dev]"
ruff check src tests
pytest -q
```

Install the vision extra to include CPU forward/backward, custom checkpoint
reload and inference integration tests. Those use synthetic inputs and random
weights; they validate execution, not detection accuracy. See
[implementation status](docs/status.md) for what has and has not been verified.

