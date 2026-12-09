"""Reproducible, audited baseline/DCCSP experiments on a shared split."""

from importlib.metadata import version
from pathlib import Path

from .dataset import audit_dataset, normalized_dataset
from .io import utc_now, write_json


def train(
    data,
    output,
    *,
    architecture="baseline",
    epochs=60,
    image_size=640,
    batch=8,
    device="cpu",
    seed=42,
    allow_sparse=False,
    smoke=False,
):
    if architecture not in {"baseline", "dccsp"}:
        raise ValueError("Architecture must be baseline or dccsp.")
    if epochs < 1 or batch < 1 or image_size < 32:
        raise ValueError("Epochs and batch must be positive; image size must be at least 32.")
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = audit_dataset(data)
    write_json(output / "audit.json", report)
    if report["errors"]:
        raise ValueError(f"Training blocked by dataset errors. Review {output / 'audit.json'}")
    sparse = [
        name
        for name, count in report["splits"]["train"]["objects"].items()
        if count < report["min_train_objects"]
    ]
    missing = [name for name, count in report["splits"]["val"]["objects"].items() if count == 0]
    if (sparse or missing) and not allow_sparse:
        raise ValueError(
            "Sparse training classes or absent validation classes. Review audit.json; "
            "--allow-sparse explicitly permits an exploratory run."
        )
    from ultralytics import YOLO
    from ultralytics.utils.torch_utils import init_seeds

    from .dccsp import DCCSPTrainer

    normalized = normalized_dataset(data, output / "data.yaml")
    init_seeds(seed, deterministic=True)
    arguments = dict(
        data=str(normalized),
        epochs=1 if smoke else epochs,
        imgsz=image_size,
        batch=batch,
        device=device,
        seed=seed,
        deterministic=True,
        pretrained=False,
        optimizer="SGD",
        lr0=0.01,
        momentum=0.937,
        weight_decay=0.0005,
        patience=0,
        amp=False,
        workers=0,
        cache=False,
        close_mosaic=0 if smoke else 10,
        project=str(output),
        name="train",
        exist_ok=False,
        plots=not smoke,
    )
    metadata = {
        "created_at": utc_now(),
        "architecture": architecture,
        "implementation": "Ultralytics YOLOv9t; optional residual DCCSP refinement at two stages",
        "paper_reproduction": False,
        "initialization": "from_scratch",
        "dataset_fingerprint": report["fingerprint"],
        "classes": report["classes"],
        "ultralytics": version("ultralytics"),
        "torch": version("torch"),
        "smoke_only": smoke,
        "allow_sparse": allow_sparse,
        "arguments": arguments,
        "status": "running",
    }
    write_json(output / "experiment.json", metadata)
    try:
        model = YOLO("yolov9t.yaml", task="detect")
        if architecture == "dccsp":
            model.train(trainer=DCCSPTrainer, **arguments)
        else:
            model.train(**arguments)
        metadata["status"] = "completed"
    except Exception:
        metadata["status"] = "failed"
        raise
    finally:
        metadata["finished_at"] = utc_now()
        write_json(output / "experiment.json", metadata)
    return metadata


def evaluate(weights, data, output, *, split="test", device="cpu", image_size=640):
    if split not in {"val", "test"}:
        raise ValueError("Evaluation split must be val or test.")
    report = audit_dataset(data)
    if report["errors"] or split not in report["splits"]:
        raise ValueError("Evaluation requires a clean dataset with the selected split.")
    from .vision import YOLODetector

    detector = YOLODetector(weights, device=device, image_size=image_size)
    expected = report["classes"]
    actual = [detector.model.names[i] for i in range(len(detector.model.names))]
    if actual != expected:
        raise ValueError(
            "Checkpoint class order differs from dataset; evaluation would be invalid."
        )
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    normalized = normalized_dataset(data, output / "data.yaml")
    metrics = detector.model.val(
        data=str(normalized),
        split=split,
        device=device,
        imgsz=image_size,
        workers=0,
        project=str(output),
        name="validation",
    )
    result = {
        "created_at": utc_now(),
        "split": split,
        "dataset_fingerprint": report["fingerprint"],
        "model": detector.metadata,
        "metrics": {key: float(value) for key, value in metrics.results_dict.items()},
        "per_class": [
            {
                "class_id": int(cid),
                "class_name": expected[int(cid)],
                "precision": float(metrics.box.p[i]),
                "recall": float(metrics.box.r[i]),
                "map50": float(metrics.box.ap50[i]),
                "map50_95": float(metrics.box.ap[i]),
            }
            for i, cid in enumerate(metrics.box.ap_class_index)
        ],
        "warnings": report["warnings"],
    }
    write_json(output / "metrics.json", result)
    return result
