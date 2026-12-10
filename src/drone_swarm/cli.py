"""Cross-platform CLI. All model imports are lazy."""

import argparse
import json
import sys
from pathlib import Path

import yaml

from .dataset import audit_dataset, save_audit
from .io import IMAGE_EXTENSIONS, process_frame


def add_model_options(parser):
    parser.add_argument("--weights", type=Path, help="Existing trusted .pt checkpoint")
    parser.add_argument("--device", default="cpu", help="cpu or CUDA index such as 0")
    parser.add_argument("--confidence", type=float, default=0.25)
    parser.add_argument("--image-size", type=int, default=640)


def make_detector(args):
    if args.weights is None:
        return None
    from .vision import YOLODetector

    return YOLODetector(
        args.weights, confidence=args.confidence, image_size=args.image_size, device=args.device
    )


def parser():
    root = argparse.ArgumentParser(description="Drone Swarm ground station")
    commands = root.add_subparsers(dest="command", required=True)
    audit = commands.add_parser("audit", help="Audit YOLO labels, coverage and duplicate images")
    audit.add_argument("data", type=Path, help="Dataset data.yaml")
    audit.add_argument("--output", type=Path, default=Path("runs/dataset-audit.json"))
    audit.add_argument("--min-train-objects", type=int, default=20)
    audit.add_argument("--near-distance", type=int, default=4)

    download = commands.add_parser("download", help="Download the configured Roboflow export")
    download.add_argument("--config", type=Path, default=Path("configs/roboflow-v1.yaml"))
    download.add_argument("--destination", type=Path, default=Path("data/mosquito-v1"))

    for name in ("capture", "predict"):
        predict = commands.add_parser(
            name,
            help="Save images and metadata"
            if name == "capture"
            else "Detect objects in local images using trained weights",
        )
        predict.add_argument("source", type=Path, help="One image or an image directory")
        predict.add_argument("--output", type=Path, default=Path("runs/captures"))
        predict.add_argument("--device-id", default="local")
        predict.add_argument(
            "--captured-at", help="Optional actual capture time, including timezone"
        )
        add_model_options(predict)

    serve = commands.add_parser("serve", help="Start the image receiver and recent-captures viewer")
    serve.add_argument("--output", type=Path, default=Path("runs/captures"))
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    add_model_options(serve)

    record = commands.add_parser("record", help="Record ESP32-CAM MJPEG video without ML")
    record.add_argument("--url", required=True, help="Camera stream, e.g. http://192.168.1.50:81/stream")
    record.add_argument("--output", type=Path, help="New session directory; defaults to runs/video/TIME")
    record.add_argument("--device-id", default="esp32-cam-1")
    record.add_argument("--seconds", type=float, default=60, help="Duration; 0 records until Ctrl+C")
    record.add_argument("--fps", type=float, default=8, help="AVI playback FPS, not measured camera FPS")
    record.add_argument("--timeout", type=float, default=5, help="Network read timeout in seconds")
    record.add_argument("--save-frames", action="store_true", help="Also save untouched JPEG frames")

    train = commands.add_parser("train", help="Train a baseline or experimental DCCSP model")
    train.add_argument("data", type=Path)
    train.add_argument("--output", type=Path, required=True, help="New experiment directory")
    train.add_argument("--architecture", choices=["baseline", "dccsp"], default="baseline")
    train.add_argument("--epochs", type=int, default=60)
    train.add_argument("--batch", type=int, default=8)
    train.add_argument("--image-size", type=int, default=640)
    train.add_argument("--device", default="cpu")
    train.add_argument("--seed", type=int, default=42)
    train.add_argument(
        "--allow-sparse", action="store_true", help="Permit exploratory sparse-class training"
    )
    train.add_argument("--smoke", action="store_true", help="One epoch to check integration only")

    evaluate = commands.add_parser("evaluate", help="Evaluate a checkpoint on a held-out split")
    evaluate.add_argument("data", type=Path)
    evaluate.add_argument("--weights", type=Path, required=True)
    evaluate.add_argument("--output", type=Path, required=True)
    evaluate.add_argument("--split", choices=["val", "test"], default="test")
    evaluate.add_argument("--device", default="cpu")
    evaluate.add_argument("--image-size", type=int, default=640)
    return root


def run(args):
    if args.command == "audit":
        report = audit_dataset(
            args.data, min_train_objects=args.min_train_objects, near_distance=args.near_distance
        )
        save_audit(report, args.output)
        print(
            json.dumps(
                {key: report[key] for key in ("ok", "classes", "splits", "errors", "warnings")},
                indent=2,
            )
        )
        print(f"Full audit: {args.output}")
        return 0 if report["ok"] else 2
    if args.command == "download":
        from .download import download_dataset

        print(download_dataset(args.config, args.destination))
    elif args.command in {"capture", "predict"}:
        if args.command == "predict" and args.weights is None:
            raise ValueError(
                "predict requires --weights. Use capture to save images without inference."
            )
        detector = make_detector(args)
        if args.source.is_dir():
            files = sorted(p for p in args.source.iterdir() if p.suffix.lower() in IMAGE_EXTENSIONS)
        else:
            files = [args.source]
        if not files:
            raise ValueError("No supported images found in the source directory.")
        for path in files:
            result, directory = process_frame(
                path.read_bytes(),
                args.output,
                detector=detector,
                device_id=args.device_id,
                captured_at=args.captured_at,
                source_name=path.name,
            )
            print(json.dumps({"mode": result["mode"], "result": str(directory / "result.json")}))
    elif args.command == "serve":
        import uvicorn

        from .server import create_app

        uvicorn.run(create_app(args.output, make_detector(args)), host=args.host, port=args.port)
    elif args.command == "record":
        from .video import record_stream

        print("Recording camera video without ML. Press Ctrl+C to stop.", file=sys.stderr)
        directory, summary = record_stream(
            args.url,
            args.output,
            device_id=args.device_id,
            seconds=args.seconds,
            fps=args.fps,
            timeout=args.timeout,
            save_frames=args.save_frames,
        )
        print(json.dumps({"directory": str(directory), **summary}, indent=2))
    elif args.command == "train":
        from .training import train

        train(
            args.data,
            args.output,
            architecture=args.architecture,
            epochs=args.epochs,
            image_size=args.image_size,
            batch=args.batch,
            device=args.device,
            seed=args.seed,
            allow_sparse=args.allow_sparse,
            smoke=args.smoke,
        )
    elif args.command == "evaluate":
        from .training import evaluate

        evaluate(
            args.weights,
            args.data,
            args.output,
            split=args.split,
            device=args.device,
            image_size=args.image_size,
        )
    return 0


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        code = run(args)
    except ModuleNotFoundError as exc:
        print(
            f"Missing optional dependency: {exc.name}. Install the web, video, vision or data extra as needed.",
            file=sys.stderr,
        )
        code = 2
    except (ValueError, OSError, yaml.YAMLError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        code = 2
    raise SystemExit(code)

