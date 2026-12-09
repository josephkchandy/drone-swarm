import pytest

from drone_swarm.cli import main


def test_capture_command_and_predict_requires_weights(dataset, tmp_path, capsys):
    image = dataset.parent / "test/images/sample.png"
    with pytest.raises(SystemExit) as status:
        main(["capture", str(image), "--output", str(tmp_path / "captures")])
    assert status.value.code == 0
    assert "capture_only" in capsys.readouterr().out
    with pytest.raises(SystemExit) as status:
        main(["predict", str(image)])
    assert status.value.code == 2
    assert "requires --weights" in capsys.readouterr().err


def test_audit_cli_reports_failure(dataset, tmp_path):
    (dataset.parent / "train/labels/sample.txt").unlink()
    with pytest.raises(SystemExit) as status:
        main(["audit", str(dataset), "--output", str(tmp_path / "audit.json")])
    assert status.value.code == 2
    assert (tmp_path / "audit.json").exists()


def test_missing_download_credentials_does_not_start_a_download(tmp_path, monkeypatch):
    import sys

    from drone_swarm.download import download_dataset

    monkeypatch.delenv("ROBOFLOW_API_KEY", raising=False)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    with pytest.raises(ValueError, match="ROBOFLOW_API_KEY"):
        download_dataset("configs/roboflow-v1.yaml", tmp_path / "not-created")
    assert not (tmp_path / "not-created").exists()
