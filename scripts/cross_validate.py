"""Measure Tiny U-Net stability on three folds of the source corrosion train set."""

import json
import random
import statistics
from collections import defaultdict
from pathlib import Path

import yaml

from scripts.model_pipeline import evaluate, fit, prepare, write_json


def main():
    settings = yaml.safe_load(Path("params.yaml").read_text(encoding="utf-8"))["comparison"]
    config = settings | {"epochs": settings["cv_epochs"], "training_cap": settings["cv_cap"]}
    manifest = json.loads(prepare("corrosion", config).read_text(encoding="utf-8"))
    classes = defaultdict(list)
    sample = [item for item in manifest["records"] if item["split"] == "train"]
    for item in sample[:config["training_cap"]]:
        classes[tuple(sorted({entry["label"] for entry in item["annotations"]}))].append(item)
    folds = [[] for _ in range(config["folds"])]
    rng = random.Random(config["seed"])
    for group in classes.values():
        rng.shuffle(group)
        offset = min(range(len(folds)), key=lambda index: len(folds[index]))
        for index, item in enumerate(group):
            folds[(offset + index) % len(folds)].append(item)
    rows = []
    root = Path("artifacts/pipeline/cross-validation")
    for index in range(len(folds)):
        base = root / f"fold-{index + 1}"
        subset = base / "manifest.json"
        records = [
            record | {"split": "validation" if fold == index else "train"}
            for fold, group in enumerate(folds) for record in group
        ]
        write_json(subset, manifest | {"records": records})
        checkpoint = base / "corrosion_cv.pt"
        fit("corrosion", "tiny_unet", subset, checkpoint, config, "auto")
        row = evaluate("corrosion", checkpoint, subset, "validation", config, base, "Internal CV")
        rows.append({key: row[key] for key in (
            "samples", "training_samples", "mean_iou", "mean_dice", "run_id", "train_run_id",
        )})
    write_json(Path("reports/corrosion_cross_validation.json"), {
        "method": "Seeded label-stratified folds of a 128-image source-training subset",
        "rows": rows,
        "mean": {
            key: statistics.mean(row[key] for row in rows) for key in ("mean_iou", "mean_dice")
        },
        "sample_std": {
            key: statistics.stdev(row[key] for row in rows) for key in ("mean_iou", "mean_dice")
        },
    })


if __name__ == "__main__":
    main()
