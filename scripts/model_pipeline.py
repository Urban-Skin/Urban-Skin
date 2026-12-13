"""Prepare, train, evaluate and log reproducible segmentation candidates."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

import yaml

DATASETS = ("dacl10k", "walls", "facade", "corrosion", "floodnet")
ARCHITECTURES = ("tiny_unet", "residual_unet")


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_suffix(path.suffix + ".tmp")
    pending.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    pending.replace(path)


def read_json(path):
    return path and json.loads(path.read_text(encoding="utf-8"))


def manifest_path(dataset):
    return Path(f"data/processed/defense_{dataset}.json")


def prepare(dataset, config):
    from urban_skin.data.prepare import prepare_manifest
    from urban_skin.data.prepare_datasets import prepare as prepare_universal

    native = Path(f"data/processed/{dataset}_manifest.json")
    if dataset == "dacl10k":
        document = prepare_manifest(Path("data/dacl10k"), native)
    else:
        prepare_universal(dataset, Path("data"), native.parent)
        document = read_json(native)
    if dataset == "walls":
        groups = {}
        for record in document["records"]:
            original = Path(record["image"]).name.split(".rf.", 1)[0]
            groups.setdefault(original, []).append(record)
        keys = sorted(groups)
        random.Random(config["seed"]).shuffle(keys)
        holdout = max(len(keys) // 10, 1)
        for index, key in enumerate(keys):
            split = "test" if index < holdout else (
                "validation" if index < 2 * holdout else "train"
            )
            for record in groups[key]:
                record["split"] = split
    random.Random(config["seed"]).shuffle(document["records"])
    result = manifest_path(dataset)
    write_json(result, document)
    print(dataset, dict(Counter(record["split"] for record in document["records"])), flush=True)
    return result


def fit(dataset, architecture, manifest, output, config, device_name):
    import mlflow
    import torch
    from torch import nn
    from torch.utils.data import DataLoader

    from urban_skin.data.segmentation_dataset import Dacl10kSegmentationDataset
    from urban_skin.data.universal_segmentation_dataset import UniversalSegmentationDataset
    from urban_skin.models.losses import pixel_class_weights
    from urban_skin.models.segmentation import build_segmentation_model

    torch.set_num_threads(config["cpu_threads"])
    torch.manual_seed(config["seed"])
    if device_name == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but this PyTorch installation cannot use it.")
    device = "cuda" if device_name != "cpu" and torch.cuda.is_available() else "cpu"
    classes = read_json(manifest)["classes"]
    loader_type = (
        Dacl10kSegmentationDataset if dataset == "dacl10k" else UniversalSegmentationDataset
    )
    source = loader_type(manifest, "train", config["image_size"], config["training_cap"])
    if len(source) == 0:
        raise ValueError(f"No training images for {dataset}")
    samples = [source[index] for index in range(len(source))]
    weights = pixel_class_weights(samples, len(classes) + 1).to(device)
    loader = DataLoader(samples, batch_size=config["batch_size"], shuffle=True)
    model = build_segmentation_model(architecture, len(classes) + 1).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=config["learning_rate"])
    loss = nn.CrossEntropyLoss(weight=weights)
    history = []
    output.parent.mkdir(parents=True, exist_ok=True)
    mlflow.set_experiment(f"urban-skin/{dataset}/{architecture}")
    with mlflow.start_run(run_name=f"{output.parent.parent.name}-{output.stem}") as run:
        mlflow.log_params({
            "dataset": dataset, "architecture": architecture, "samples": len(source),
            "device": device, "torch_version": str(torch.__version__),
            "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(), **config,
        })
        for epoch in range(1, config["epochs"] + 1):
            total = 0.0
            for images, masks in loader:
                optimizer.zero_grad(set_to_none=True)
                value = loss(model(images.to(device)), masks.to(device))
                value.backward()
                optimizer.step()
                total += value.item() * len(images)
            average = total / len(source)
            history.append({"epoch": epoch, "train_loss": average})
            mlflow.log_metric("train_loss", average, step=epoch)
            print(f"{dataset} {architecture} {device} epoch {epoch}: {average:.5f}", flush=True)
        temporary = output.with_suffix(".tmp")
        torch.save({
            "model_state": model.cpu().state_dict(), "classes": classes, "dataset": dataset,
            "architecture": architecture, "number_of_classes": len(classes) + 1,
            "image_size": config["image_size"], "history": history,
            "training_samples": len(source), "device": device, "train_run_id": run.info.run_id,
        }, temporary)
        temporary.replace(output)
        mlflow.log_artifact(str(output))


def evaluate(dataset, path, manifest, split, config, report_dir, variant):
    import mlflow
    import torch

    from scripts.measure_results import measure

    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    mlflow.set_experiment(f"urban-skin/{dataset}/{checkpoint['architecture']}")
    with mlflow.start_run(run_name=f"{variant}-{split}-{path.stem}") as run:
        report = measure(argparse.Namespace(
            checkpoint=path, dataset=dataset, manifest=manifest, split=split,
            max_samples=config["validation_cap"] if split == "validation" else None,
            threads=config["cpu_threads"], latency_runs=20 if split == "validation" else 0,
            confusion_matrix=None, variant=variant, training_samples=checkpoint["training_samples"],
            training_sample_cap=config["training_cap"], epochs=len(checkpoint["history"]),
            run_id=run.info.run_id, experiment_id=run.info.experiment_id,
            train_run_id=checkpoint["train_run_id"], note="Seeded comparison protocol.",
        ))
        report["device"] = checkpoint["device"]
        mlflow.log_params({
            "dataset": dataset, "architecture": report["architecture"],
            f"{split}_samples": report["samples"], "image_size": report["image_size"],
            "checkpoint_sha256": report["checkpoint_sha256"],
            "train_run_id": report["train_run_id"],
        })
        mlflow.log_metrics({
            f"{split}_{key}": report[key]
            for key in ("mean_iou", "mean_dice", "precision", "recall") if report[key] is not None
        })
        mlflow.log_metric("parameter_count", report["parameter_count"])
        if report["latency_ms"] is not None:
            mlflow.log_metric("cpu_forward_median_ms", report["latency_ms"])
        target = report_dir / f"{path.stem}_{split}.json"
        write_json(target, report)
        mlflow.log_artifact(str(target))
    print(f"{dataset} {path.stem} {split}: mIoU={report['mean_iou']}", flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("prepare", "train", "evaluate", "all"))
    parser.add_argument("--dataset", choices=(*DATASETS, "all"), default="all")
    parser.add_argument("--work-dir", type=Path, default=Path("artifacts/pipeline/comparison"))
    parser.add_argument("--publish", type=Path, help="Optional aggregate evaluation report")
    parser.add_argument("--device", choices=("cpu", "cuda", "auto"), default="auto")
    parser.add_argument("--training-cap", type=int)
    parser.add_argument("--epochs", type=int)
    args = parser.parse_args()
    config = yaml.safe_load(Path("params.yaml").read_text(encoding="utf-8"))["comparison"]
    if args.training_cap is not None:
        config["training_cap"] = args.training_cap
    if args.epochs is not None:
        config["epochs"] = args.epochs
    rows = []
    for dataset in DATASETS if args.dataset == "all" else (args.dataset,):
        manifest = manifest_path(dataset)
        if args.stage in ("prepare", "all"):
            prepare(dataset, config)
        directory = args.work_dir / dataset
        checkpoints = [
            directory / "train" / f"{dataset}_{architecture}.pt" for architecture in ARCHITECTURES
        ]
        if args.stage in ("train", "all"):
            for architecture, path in zip(ARCHITECTURES, checkpoints):
                fit(dataset, architecture, manifest, path, config, args.device)
        if args.stage in ("evaluate", "all"):
            variant = "Matched budget" if args.epochs is None else "Pipeline run"
            validation = [
                evaluate(dataset, path, manifest, "validation", config, directory / "eval", variant)
                for path in checkpoints
            ]
            rows.extend(validation)
            if any(row["split"] == "test" for row in read_json(manifest)["records"]):
                best = max(validation, key=lambda row: row["mean_iou"])
                checkpoint = directory / "train" / best["checkpoint"]
                rows.append(evaluate(
                    dataset, checkpoint, manifest, "test", config, directory / "eval", variant,
                ))
            write_json(directory / "eval" / "results.json", {"results": [
                row for row in rows if row["dataset"] == dataset
            ]})
            if args.publish:
                write_json(args.publish, {"results": rows})


if __name__ == "__main__":
    main()
