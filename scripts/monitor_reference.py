"""Build the serving model's drift reference from the labeled validation split."""

import json
from pathlib import Path

import numpy as np
from PIL import Image

from scripts.model_pipeline import write_json


def main():
    reports = Path("reports")
    score = json.loads(
        (reports / "model_comparison_corrosion_weighted.json").read_text(encoding="utf-8")
    )
    manifest = json.loads(
        Path("data/processed/corrosion_manifest.json").read_text(encoding="utf-8")
    )
    records = [row for row in manifest["records"] if row["split"] == "validation"]
    if len(records) != score["samples"]:
        raise ValueError("The reference must use the same validation sample set as the score.")
    buckets = [0, 0, 0, 0]
    for row in records:
        with Image.open(row["image"]) as source:
            size = score["image_size"]
            image = source.convert("RGB").resize((size, size), Image.Resampling.BILINEAR)
            level = float(np.asarray(image, dtype=np.float32).mean() / 255)
        buckets[min(int(level * 4), 3)] += 1
    cm = score["confusion_matrix"]
    prediction_counts = [sum(column) for column in zip(*cm["counts"])]
    write_json(reports / "monitoring_reference.json", {
        "dataset": "corrosion", "checkpoint_sha256": score["checkpoint_sha256"],
        "samples": len(records), "classes": cm["classes"],
        "prediction_fractions": [value / sum(prediction_counts) for value in prediction_counts],
        "brightness_fractions": [value / len(records) for value in buckets],
    })


if __name__ == "__main__":
    main()
