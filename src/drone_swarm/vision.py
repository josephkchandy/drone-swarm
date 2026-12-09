"""Optional model backend: importing the base package never requires PyTorch."""

import hashlib
import threading
from pathlib import Path
from time import perf_counter

from PIL import Image


class YOLODetector:
    def __init__(self, weights, *, confidence=0.25, image_size=640, device="cpu"):
        if not 0 <= confidence <= 1 or image_size < 32:
            raise ValueError("Confidence must be in 0..1 and image size at least 32.")
        weights = Path(weights)
        if not weights.is_file() or weights.suffix != ".pt":
            raise ValueError("Provide an existing, trusted .pt checkpoint file.")
        from ultralytics import YOLO

        # Keep custom classes importable when reloading this project's own checkpoints.
        from . import dccsp  # noqa: F401

        self.model = YOLO(str(weights), task="detect")
        self.confidence, self.image_size, self.device = confidence, image_size, device
        self.metadata = {
            "weights_name": weights.name,
            "weights_sha256": hashlib.sha256(weights.read_bytes()).hexdigest(),
            "classes": self.model.names,
            "confidence_threshold": confidence,
            "image_size": image_size,
            "device": device,
        }
        self.lock = threading.Lock()

    def predict(self, image):
        with self.lock:
            started = perf_counter()
            result = self.model.predict(
                source=image,
                conf=self.confidence,
                imgsz=self.image_size,
                device=self.device,
                verbose=False,
            )[0]
            detections = []
            for box in result.boxes:
                cid = int(box.cls.item())
                detections.append(
                    {
                        "class_id": cid,
                        "class_name": result.names[cid],
                        "confidence": float(box.conf.item()),
                        "xyxy": [float(x) for x in box.xyxy[0].tolist()],
                    }
                )
            elapsed = (perf_counter() - started) * 1000
            # Ultralytics plot() returns BGR; Pillow needs RGB.
            annotated = Image.fromarray(result.plot()[..., ::-1])
        return {
            "model": self.metadata,
            "detections": detections,
            "inference_ms": round(elapsed, 3),
            "annotated": annotated,
        }
