"""Train YOLO11n on wall boxes and report its separate detection metrics."""

import argparse
import json
from pathlib import Path

import mlflow
import torch

from scripts.model_pipeline import manifest_path, write_json
from urban_skin.data.prepare_yolo import _link
from urban_skin.models.train_yolo import train


def main():
    from ultralytics import YOLO

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=("cpu", "0"), default="cpu")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--weights", default="yolo11n.yaml")
    parser.add_argument("--report", type=Path, default=Path("reports/walls_detection.json"))
    parser.add_argument("--run-name", choices=("scratch", "transfer"), default="scratch")
    args = parser.parse_args()
    torch.set_num_threads(3)
    manifest = json.loads(manifest_path("walls").read_text(encoding="utf-8"))
    root = Path("artifacts/wall_detection").resolve()
    prepared = root / "data"
    split_counts = {}
    for source, target in (("train", "train"), ("validation", "val"), ("test", "test")):
        records = [row for row in manifest["records"] if row["split"] == source]
        if target == "train":
            records = records[:256]
        split_counts[target] = len(records)
        for row in records:
            image = Path(row["image"]).resolve()
            label = image.parent.parent / "labels" / f"{image.stem}.txt"
            _link(image, prepared / target / "images" / image.name)
            _link(label, prepared / target / "labels" / label.name)
    yaml_path = prepared / "data.yaml"
    yaml_path.write_text("\n".join((
        f"path: {json.dumps(prepared.as_posix())}", "train: train/images",
        "val: val/images", "test: test/images", f"names: {json.dumps(manifest['classes'])}", "",
    )), encoding="utf-8")
    checkpoint = root / f"walls_yolo11n_{args.run_name}.pt"
    experiment = "urban-skin/walls/yolo11n"
    summary = train(argparse.Namespace(
        data_yaml=yaml_path, weights=args.weights, epochs=args.epochs, image_size=192,
        batch_size=8, device=args.device, fraction=1.0, project=root / "runs",
        run_name=f"wall-box-detector-{args.run_name}", experiment=experiment,
        tracking_uri="file:./mlruns",
        seed=42, output=checkpoint,
    ))
    model = YOLO(checkpoint)
    with mlflow.start_run(run_name=f"wall-box-detector-{args.run_name}-held-out") as run:
        result = model.val(
            data=str(yaml_path), split="test", imgsz=192, batch=8,
            workers=0, plots=False, device=args.device, project=str(root / "runs"), name="test",
        )
        scores = {
            "precision": float(result.box.mp), "recall": float(result.box.mr),
            "map50": float(result.box.map50), "map50_95": float(result.box.map),
            "inference_ms_per_image": float(result.speed["inference"]),
        }
        mlflow.log_params({"dataset": "walls", "architecture": "yolo11n", **split_counts})
        mlflow.log_metrics({f"test_{key}": value for key, value in scores.items()})
        write_json(args.report, {
            "task": "box detection", "checkpoint": str(checkpoint.relative_to(Path.cwd())),
            "images": split_counts, "validation": summary["metrics"], "test": scores,
            "device": args.device, "epochs": args.epochs, "image_size": 192,
            "starting_weights": Path(args.weights).name, "variant": args.run_name,
            "parameter_count": sum(p.numel() for p in model.model.parameters()),
            "test_run_id": run.info.run_id,
        })


if __name__ == "__main__":
    main()
