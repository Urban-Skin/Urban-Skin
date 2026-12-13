"""Load Urban Skin checkpoints and their foreground class vocabulary."""

import json
from pathlib import Path


def manifest_classes(dataset: str, manifest: Path | None = None) -> list[str]:
    path = manifest or Path(f"data/processed/{dataset}_manifest.json")
    if not path.is_file():
        return []
    return list(json.loads(path.read_text(encoding="utf-8"))["classes"])


def load_checkpoint(path: Path, dataset: str, manifest: Path | None = None):
    import torch

    from .segmentation import build_segmentation_model

    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    classes = checkpoint.get("classes") or manifest_classes(dataset, manifest)
    if len(classes) != checkpoint["number_of_classes"] - 1:
        raise ValueError(f"Checkpoint class metadata does not match the {dataset} output.")
    model = build_segmentation_model(
        checkpoint.get("architecture", "tiny_unet"), checkpoint["number_of_classes"]
    )
    model.load_state_dict(checkpoint["model_state"])
    return model.eval(), classes, checkpoint
