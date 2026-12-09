import pytest

pytest.importorskip("torch")
pytest.importorskip("ultralytics")

import torch
from ultralytics import YOLO
from ultralytics.nn.tasks import DetectionModel
from ultralytics.utils import DEFAULT_CFG_DICT

from drone_swarm.dccsp import DCCSPDetectionModel, DCCSPRefinement
from drone_swarm.io import process_frame
from drone_swarm.vision import YOLODetector

pytestmark = pytest.mark.vision


@pytest.mark.parametrize("model_class", [DetectionModel, DCCSPDetectionModel])
def test_models_have_finite_loss_and_custom_blocks_receive_gradients(model_class):
    from types import SimpleNamespace

    torch.set_num_threads(2)
    model = model_class("yolov9t.yaml", nc=2, verbose=False)
    model.args = SimpleNamespace(**DEFAULT_CFG_DICT)
    model.train()
    batch = {
        "img": torch.rand(2, 3, 64, 64),
        "batch_idx": torch.tensor([0, 1]),
        "cls": torch.zeros(2, 1),
        "bboxes": torch.tensor([[0.5, 0.5, 0.3, 0.3]] * 2),
    }
    loss, _ = model(batch)
    assert torch.isfinite(loss).all()
    loss.sum().backward()
    if model_class is DCCSPDetectionModel:
        blocks = [m for m in model.modules() if isinstance(m, DCCSPRefinement)]
        assert len(blocks) == 2
        for block in blocks:
            gradients = [p.grad for p in block.parameters()]
            assert all(g is not None and torch.isfinite(g).all() for g in gradients)
            assert any(g.abs().sum() > 0 for g in gradients)


def test_custom_checkpoint_reload_and_real_inference_path(tmp_path, image_bytes):
    torch.set_num_threads(2)
    wrapper = YOLO("yolov9t.yaml")
    wrapper.model = DCCSPDetectionModel("yolov9t.yaml", nc=1, verbose=False)
    wrapper.model.names = {0: "untrained_fixture"}
    checkpoint = tmp_path / "untrained.pt"
    wrapper.save(str(checkpoint))
    detector = YOLODetector(checkpoint, image_size=64)
    assert sum(isinstance(m, DCCSPRefinement) for m in detector.model.model.modules()) == 2
    result, directory = process_frame(image_bytes, tmp_path / "results", detector=detector)
    assert result["mode"] == "inference"
    assert result["model"]["classes"] == {0: "untrained_fixture"}
    assert result["inference_ms"] > 0
    assert (directory / "annotated.jpg").exists()
