from pathlib import Path

import numpy as np
import pytest
import yaml
from PIL import Image


@pytest.fixture
def dataset(tmp_path):
    """Deliberately synthetic fixtures, unrelated to project accuracy measurements."""
    root = tmp_path / "dataset"
    for index, split in enumerate(("train", "valid", "test")):
        (root / split / "images").mkdir(parents=True)
        (root / split / "labels").mkdir()
        pixels = np.random.default_rng(index).integers(0, 256, (64, 64, 3), dtype=np.uint8)
        Image.fromarray(pixels).save(root / split / "images" / "sample.png")
        (root / split / "labels" / "sample.txt").write_text("0 0.5 0.5 0.4 0.4\n")
    config = root / "data.yaml"
    config.write_text(
        yaml.safe_dump(
            {
                "train": "train/images",
                "val": "valid/images",
                "test": "test/images",
                "names": ["fixture_target"],
            }
        )
    )
    return config


@pytest.fixture
def image_bytes(dataset):
    return (Path(dataset).parent / "test/images/sample.png").read_bytes()
