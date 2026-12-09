"""Explicit Roboflow export; credentials are never saved in project metadata."""

import getpass
import os
import sys
from pathlib import Path

import yaml

from .io import utc_now, write_json


def download_dataset(config_path, destination):
    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    required = {"workspace", "project", "version", "format", "source_url", "license"}
    if not isinstance(config, dict) or not required.issubset(config):
        raise ValueError(
            "Source config requires workspace, project, version, format, source_url and license."
        )
    destination = Path(destination).resolve()
    if destination.exists():
        raise ValueError("Use a new destination directory so an existing dataset is preserved.")
    api_key = os.environ.get("ROBOFLOW_API_KEY")
    if not api_key and sys.stdin.isatty():
        api_key = getpass.getpass("Roboflow API key (hidden, not saved): ")
    if not api_key:
        raise ValueError(
            "Dataset download needs ROBOFLOW_API_KEY, or export the YOLO ZIP manually."
        )
    from roboflow import Roboflow

    try:
        dataset = (
            Roboflow(api_key=api_key)
            .workspace(config["workspace"])
            .project(config["project"])
            .version(int(config["version"]))
            .download(config["format"], location=str(destination))
        )
    except Exception:
        # SDK exceptions can embed signed URLs; do not echo them into logs.
        raise ValueError(
            "Roboflow export failed. Check the account's dataset access and connection."
        ) from None
    write_json(
        destination / "source.json",
        {
            **{key: config[key] for key in sorted(required)},
            "downloaded_at": utc_now(),
        },
    )
    return str(Path(dataset.location) / "data.yaml")
