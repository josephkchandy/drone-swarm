"""Non-destructive audit of YOLO detection exports. Never executes YAML download hooks."""

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import yaml

from .io import IMAGE_EXTENSIONS, decode_image, utc_now, write_json


def load_dataset(path):
    path = Path(path).resolve()
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise ValueError("Dataset YAML must be a mapping.")
    names = config.get("names")
    if isinstance(names, dict):
        try:
            indexed = {int(key): value for key, value in names.items()}
        except (ValueError, TypeError) as exc:
            raise ValueError("Class IDs must be contiguous integers starting at zero.") from exc
        if set(indexed) != set(range(len(indexed))):
            raise ValueError("Class IDs must be contiguous integers starting at zero.")
        names = [indexed[i] for i in range(len(indexed))]
    if not isinstance(names, list) or not names or not all(isinstance(n, str) and n for n in names):
        raise ValueError("Dataset must define a nonempty names list or ID-to-name mapping.")
    if len(set(names)) != len(names) or config.get("nc", len(names)) != len(names):
        raise ValueError("Class names must be unique and nc must match names.")
    root = Path(config.get("path") or path.parent)
    if not root.is_absolute():
        root = path.parent / root
    root = root.resolve()
    splits, warnings = {}, []
    for split in ("train", "val", "test"):
        value = config.get(split)
        if value is None:
            if split != "test":
                raise ValueError(f"Dataset YAML needs {split}.")
            continue
        if not isinstance(value, str):
            raise ValueError(
                f"{split}: this version supports a directory path, not lists or text manifests."
            )
        directory = (root / value).resolve()
        # Older Roboflow exports use ../train/images even with data.yaml at export root.
        if not directory.exists() and value.startswith("../"):
            fallback = (root / value[3:]).resolve()
            if fallback.exists():
                directory = fallback
                warnings.append(f"{split}: resolved legacy Roboflow ../ path within export root.")
        if directory.name != "images" or not directory.is_dir():
            raise ValueError(f"{split}: expected an existing split/images directory: {directory}")
        if not (directory.parent / "labels").is_dir():
            raise ValueError(f"{split}: missing sibling labels directory.")
        splits[split] = directory
    return names, splits, warnings


def audit_dataset(path, *, min_train_objects=20, near_distance=4):
    """Exact pixel overlap blocks training. Similar-image candidates require scene review."""
    if min_train_objects < 1 or not 0 <= near_distance <= 64:
        raise ValueError("Minimum objects must be positive; near distance must be in 0..64.")
    names, splits, warnings = load_dataset(path)
    errors, records, summary = [], [], {}
    hashes, signatures = defaultdict(list), []
    for split, directory in splits.items():
        counts, image_counts = Counter(), Counter()
        images = sorted(p for p in directory.iterdir() if p.suffix.lower() in IMAGE_EXTENSIONS)
        if not images:
            errors.append(f"{split}: no images.")
        if len({p.stem for p in images}) != len(images):
            errors.append(f"{split}: duplicate image stems make label pairing ambiguous.")
        background_count = 0
        for image_path in images:
            display = f"{split}/{image_path.name}"
            label_path = directory.parent / "labels" / (image_path.stem + ".txt")
            try:
                data = image_path.read_bytes()
                image = decode_image(data)
                if not label_path.is_file():
                    raise ValueError("missing label; verified background needs an empty label file")
                labels = []
                for line_number, line in enumerate(
                    label_path.read_text(encoding="utf-8").splitlines(), 1
                ):
                    if not line.strip():
                        continue
                    values = np.asarray([float(x) for x in line.split()])
                    if len(values) != 5 or not np.isfinite(values).all():
                        raise ValueError(f"label line {line_number}: expected five finite numbers")
                    cid, x, y, w, h = values
                    if not cid.is_integer() or not 0 <= cid < len(names):
                        raise ValueError(f"label line {line_number}: invalid class ID")
                    if not (0 <= x <= 1 and 0 <= y <= 1 and 0 < w <= 1 and 0 < h <= 1):
                        raise ValueError(f"label line {line_number}: invalid normalized box")
                    if (
                        x - w / 2 < -0.001
                        or y - h / 2 < -0.001
                        or x + w / 2 > 1.001
                        or y + h / 2 > 1.001
                    ):
                        raise ValueError(f"label line {line_number}: box extends outside image")
                    labels.append(values.tolist())
                counts.update(int(row[0]) for row in labels)
                image_counts.update(set(int(row[0]) for row in labels))
                background_count += not labels
                pixel_hash = hashlib.sha256(f"{image.size}".encode() + image.tobytes()).hexdigest()
                gray = np.asarray(image.convert("L").resize((9, 8)), dtype=np.int16)
                dhash = int(
                    "".join("1" if x else "0" for x in (gray[:, 1:] > gray[:, :-1]).flat), 2
                )
                record = {
                    "split": split,
                    "image": display,
                    "source_sha256": hashlib.sha256(data).hexdigest(),
                    "pixel_sha256": pixel_hash,
                    "label_sha256": hashlib.sha256(json.dumps(sorted(labels)).encode()).hexdigest(),
                    "width": image.width,
                    "height": image.height,
                }
                records.append(record)
                hashes[pixel_hash].append(record)
                # A flat image has an uninformative perceptual hash; do not flag candidates for it.
                if gray.std() > 2:
                    signatures.append((dhash, record))
            except (ValueError, OSError, UnicodeError) as exc:
                errors.append(f"{display}: {exc}")
        image_stems = {p.stem for p in images}
        orphans = sorted(
            p.name for p in (directory.parent / "labels").glob("*.txt") if p.stem not in image_stems
        )
        if orphans:
            errors.append(f"{split}: orphan label files: {', '.join(orphans[:10])}")
        summary[split] = {
            "images": len(images),
            "background_images": background_count,
            "objects": {name: counts[i] for i, name in enumerate(names)},
            "images_per_class": {name: image_counts[i] for i, name in enumerate(names)},
        }
    duplicates = []
    for group in hashes.values():
        if len(group) > 1:
            duplicates.append([r["image"] for r in group])
            if len({r["split"] for r in group}) > 1:
                errors.append(
                    "Exact image leakage across splits: " + ", ".join(r["image"] for r in group)
                )
            else:
                warnings.append("Repeated image within a split: " + group[0]["image"])
            if len({r["label_sha256"] for r in group}) > 1:
                errors.append("Identical images have inconsistent labels: " + group[0]["image"])
    near_candidates = []
    # Candidate scan is bounded for large exports; exact hashes above always cover every image.
    if len(signatures) <= 3000:
        for i, (left_hash, left) in enumerate(signatures):
            for right_hash, right in signatures[i + 1 :]:
                if left["split"] == right["split"] or left["pixel_sha256"] == right["pixel_sha256"]:
                    continue
                distance = (left_hash ^ right_hash).bit_count()
                if distance <= near_distance:
                    if len(near_candidates) < 100:
                        near_candidates.append(
                            {"images": [left["image"], right["image"]], "hash_distance": distance}
                        )
        if near_candidates:
            warnings.append(
                "Similar images cross splits; review candidates and group by source scene/video."
            )
    else:
        warnings.append(
            "Near-duplicate scan skipped above 3000 informative images; review source groups."
        )
    for name in names:
        if summary["train"]["objects"][name] < min_train_objects:
            warnings.append(
                f"Sparse training class {name!r}: fewer than {min_train_objects} objects."
            )
        for split in ("val", "test"):
            if split in summary and summary[split]["objects"][name] == 0:
                warnings.append(
                    f"{split}: class {name!r} has no objects; its recall cannot be evaluated."
                )
    fingerprint = hashlib.sha256(
        json.dumps({"names": names, "records": records}, sort_keys=True).encode()
    ).hexdigest()
    return {
        "schema_version": 1,
        "created_at": utc_now(),
        "dataset_yaml": str(Path(path).resolve()),
        "fingerprint": fingerprint,
        "classes": names,
        "splits": summary,
        "manifest": records,
        "errors": errors,
        "warnings": warnings,
        "duplicates": duplicates,
        "near_duplicate_candidates": near_candidates,
        "ok": not errors,
        "min_train_objects": min_train_objects,
    }


def save_audit(report, output):
    write_json(output, report)


def normalized_dataset(path, destination):
    """Emit only vetted local paths and class names for Ultralytics."""
    names, splits, _ = load_dataset(path)
    config = {key: str(value) for key, value in splits.items()}
    config["names"] = names
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    return destination
