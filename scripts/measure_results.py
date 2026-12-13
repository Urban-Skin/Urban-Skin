"""Measure an existing segmentation checkpoint on a labeled split without training."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
from time import perf_counter_ns

import torch
from torch.utils.data import DataLoader

from urban_skin.data.segmentation_dataset import Dacl10kSegmentationDataset
from urban_skin.data.universal_segmentation_dataset import UniversalSegmentationDataset
from urban_skin.models.segmentation import build_segmentation_model


def save_confusion_matrix(path: Path, counts: torch.Tensor, classes: list[str]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    totals = counts.sum(dim=1, keepdim=True)
    rates = counts / totals.clamp_min(1)
    labels = [name.replace("_", " ").removesuffix(" Steel Corrosion") for name in classes]
    figure, axes = plt.subplots(figsize=(7, 5), layout="constrained")
    image = axes.imshow(rates, cmap="Blues", vmin=0, vmax=1)
    figure.colorbar(image, ax=axes, label="Share of true class")
    axes.set_xticks(range(len(classes)), labels=labels, rotation=25, ha="right")
    axes.set_yticks(range(len(classes)), labels=labels)
    axes.set_xlabel("Predicted class")
    axes.set_ylabel("True class")
    axes.set_title("Pixel confusion matrix")
    for row, row_total in enumerate(totals.flatten()):
        for column in range(len(classes)):
            fraction = rates[row, column].item()
            label = f"{fraction:.1%}\n{counts[row, column]:,}" if row_total else "—"
            axes.text(
                column, row, label, ha="center", va="center",
                color="white" if fraction > 0.5 else "#172b3a",
            )
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=120)
    plt.close(figure)


def measure(args: argparse.Namespace) -> dict[str, object]:
    torch.set_num_threads(args.threads)
    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    if checkpoint.get("dataset", args.dataset) != args.dataset:
        raise ValueError("The checkpoint dataset does not match --dataset.")
    classes = checkpoint.get("classes") or manifest["classes"]
    classes = ["Background", *classes]
    number_of_classes = checkpoint["number_of_classes"]
    if len(classes) != number_of_classes:
        raise ValueError("The class labels do not match the checkpoint output channels.")

    dataset_type = (
        Dacl10kSegmentationDataset if args.dataset == "dacl10k" else UniversalSegmentationDataset
    )
    image_size = checkpoint["image_size"]
    records = dataset_type(args.manifest, args.split, image_size, args.max_samples)
    if not records or not any(
        record.get("mask") or record.get("annotations") for record in records.records
    ):
        raise ValueError(f"There are no usable labels in the requested {args.split} subset.")

    architecture = checkpoint.get("architecture", "tiny_unet")
    model = build_segmentation_model(architecture, number_of_classes)
    model.load_state_dict(checkpoint["model_state"])
    model.eval()
    counts = torch.zeros((number_of_classes, number_of_classes), dtype=torch.int64)
    latency_ms = None
    with torch.inference_mode():
        for images, masks in DataLoader(records, batch_size=4, shuffle=False, num_workers=0):
            predictions = model(images).argmax(dim=1)
            indices = number_of_classes * masks + predictions
            counts += torch.bincount(
                indices.flatten(), minlength=number_of_classes ** 2
            ).reshape(counts.shape)
        if args.latency_runs:
            image, _ = records[0]
            model_input = image.unsqueeze(0)
            for _ in range(5):
                model(model_input)
            timings = []
            for _ in range(args.latency_runs):
                start = perf_counter_ns()
                model(model_input)
                timings.append((perf_counter_ns() - start) / 1_000_000)
            latency_ms = round(median(timings), 6)

    predicted = counts.sum(dim=0)
    actual = counts.sum(dim=1)
    hits = counts.diag().double()
    union = predicted + actual - counts.diag()
    active = union[1:] > 0
    formulas = {
        "iou": hits / union.clamp_min(1),
        "dice": 2 * hits / (predicted + actual).clamp_min(1),
        "precision": hits / predicted.clamp_min(1),
        "recall": hits / actual.clamp_min(1),
    }
    means = {
        metric: round(values[1:][active].mean().item(), 6) if active.any() else None
        for metric, values in formulas.items()
    }
    per_class = {
        name: {
            metric: round(values[index].item(), 6) if union[index] else None
            for metric, values in formulas.items()
        }
        for index, name in enumerate(classes[1:], start=1)
    }
    if args.confusion_matrix:
        save_confusion_matrix(args.confusion_matrix, counts, classes)
    return {
        "dataset": args.dataset,
        "architecture": architecture,
        "variant": args.variant,
        "checkpoint": args.checkpoint.name,
        "checkpoint_sha256": hashlib.sha256(args.checkpoint.read_bytes()).hexdigest(),
        "split": args.split,
        "samples": len(records),
        "image_size": image_size,
        "training_samples": args.training_samples,
        "training_sample_cap": args.training_sample_cap,
        "epochs": args.epochs,
        "mean_iou": means["iou"],
        "mean_dice": means["dice"],
        "precision": means["precision"],
        "recall": means["recall"],
        "size_bytes": args.checkpoint.stat().st_size,
        "parameter_count": sum(p.numel() for p in model.parameters() if p.requires_grad),
        "latency_ms": latency_ms,
        "latency_forwards": args.latency_runs,
        "latency_cpu_threads": args.threads if args.latency_runs else None,
        "per_class": per_class,
        "confusion_matrix": {"classes": classes, "counts": counts.tolist()},
        "run_id": args.run_id,
        "experiment_id": args.experiment_id,
        "train_run_id": args.train_run_id,
        "source": "Read-only PyTorch evaluation of the existing checkpoint",
        "note": args.note,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--split", choices=("validation", "test"), default="validation")
    parser.add_argument("--max-samples", type=int)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--latency-runs", type=int, default=0)
    parser.add_argument("--variant", default="")
    parser.add_argument("--training-samples", type=int)
    parser.add_argument("--training-sample-cap", type=int)
    parser.add_argument("--epochs", type=int)
    parser.add_argument("--run-id")
    parser.add_argument("--experiment-id")
    parser.add_argument("--train-run-id")
    parser.add_argument("--note", default="")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--confusion-matrix", type=Path)
    args = parser.parse_args()
    if args.threads < 1 or args.latency_runs < 0:
        parser.error("Use a positive thread count and non-negative number of latency runs.")
    if args.max_samples is not None and args.max_samples < 1:
        parser.error("Use a positive --max-samples value.")
    report = measure(args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        output.write(json.dumps(report, indent=2) + "\n")
    print(f"Wrote {args.output} ({report['samples']} labeled {report['split']} images).")


if __name__ == "__main__":
    main()
