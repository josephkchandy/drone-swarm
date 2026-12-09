import shutil

import pytest
import yaml
from PIL import Image

from drone_swarm.dataset import audit_dataset, load_dataset, normalized_dataset
from drone_swarm.training import train


def test_clean_export_is_repeatable_and_reports_sparse_classes(dataset):
    report = audit_dataset(dataset)
    assert report["ok"]
    assert report["splits"]["train"]["objects"] == {"fixture_target": 1}
    assert any("Sparse" in warning for warning in report["warnings"])
    assert audit_dataset(dataset)["fingerprint"] == report["fingerprint"]
    (dataset.parent / "train/labels/sample.txt").write_text("0 0.4 0.5 0.2 0.2\n")
    assert audit_dataset(dataset)["fingerprint"] != report["fingerprint"]


def test_reencoded_identical_image_cannot_leak_across_splits(dataset):
    root = dataset.parent
    original = root / "train/images/sample.png"
    with Image.open(original) as image:
        image.save(root / "valid/images/sample.png", compress_level=0)
    report = audit_dataset(dataset)
    assert not report["ok"]
    assert any("leakage" in error for error in report["errors"])
    with pytest.raises(ValueError, match="dataset errors"):
        train(dataset, root / "blocked-training")


@pytest.mark.parametrize(
    "label",
    [
        "7 0.5 0.5 0.2 0.2",
        "0 nan 0.5 0.2 0.2",
        "0 0.99 0.5 0.4 0.4",
        "0 0.5 0.5 -0.2 0.2",
        "0.5 0.5 0.5 0.2 0.2",
        "0 0.2",
    ],
)
def test_invalid_detection_labels_fail_audit(dataset, label):
    (dataset.parent / "train/labels/sample.txt").write_text(label)
    assert not audit_dataset(dataset)["ok"]


def test_missing_labels_are_not_silently_treated_as_background(dataset):
    label = dataset.parent / "train/labels/sample.txt"
    label.unlink()
    assert not audit_dataset(dataset)["ok"]
    label.write_text("")
    report = audit_dataset(dataset)
    assert report["ok"]
    assert report["splits"]["train"]["background_images"] == 1


def test_sparse_training_requires_explicit_override(dataset):
    with pytest.raises(ValueError, match="Sparse training"):
        train(dataset, dataset.parent / "blocked-sparse")
    assert (dataset.parent / "blocked-sparse/audit.json").exists()


def test_normalized_config_excludes_download_hooks_and_supports_legacy_paths(dataset):
    config = yaml.safe_load(dataset.read_text())
    config.update(train="../train/images", names={0: "fixture_target"}, download="do not execute")
    dataset.write_text(yaml.safe_dump(config))
    names, splits, warnings = load_dataset(dataset)
    assert names == ["fixture_target"] and splits["train"].is_dir()
    assert any("legacy" in warning for warning in warnings)
    normalized = normalized_dataset(dataset, dataset.parent / "normalized.yaml")
    assert set(yaml.safe_load(normalized.read_text())) == {"train", "val", "test", "names"}


def test_orphans_and_corrupt_images_fail_audit(dataset):
    root = dataset.parent
    (root / "train/images/sample.png").write_bytes(b"corrupted")
    (root / "train/labels/orphan.txt").write_text("")
    report = audit_dataset(dataset)
    assert not report["ok"]
    assert len(report["errors"]) == 2


def test_fingerprint_is_independent_of_dataset_location(dataset, tmp_path):
    copy = tmp_path / "copy"
    shutil.copytree(dataset.parent, copy)
    assert audit_dataset(dataset)["fingerprint"] == audit_dataset(copy / "data.yaml")["fingerprint"]
