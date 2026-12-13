"""Refresh the README results and developer snapshot from local evidence."""

from __future__ import annotations

import argparse
import json
from math import isfinite
from pathlib import Path

import yaml

START = "<!-- RESULTS -->"
END = "<!-- /RESULTS -->"
ROOT = Path(__file__).resolve().parents[1]
DATASETS = {
    "dacl10k": "DACL10K",
    "walls": "Wall defects",
    "facade": "Building facade",
    "corrosion": "Corrosion",
    "floodnet": "FloodNet",
}
ARCHITECTURES = {"tiny_unet": "Tiny U-Net", "residual_unet": "Residual U-Net"}
RESULT_FIELDS = (
    "dataset", "architecture", "variant", "split", "samples", "training_samples",
    "training_sample_cap", "epochs", "image_size", "mean_iou", "mean_dice", "precision",
    "recall", "size_bytes", "parameter_count", "device", "latency_ms", "latency_forwards",
    "latency_cpu_threads", "checkpoint",
    "run_id", "experiment_id", "train_run_id", "source", "note",
)
CLASS_METRICS = ("iou", "dice", "precision", "recall")
BENCHMARK_FIELDS = (
    "dataset", "architecture", "runtime", "image_size", "warmup_runs", "timed_runs",
    "pytorch_version", "onnxruntime_version", "pytorch_ms", "onnx_ms",
    "pixel_class_agreement", "largest_logit_difference", "input",
)
NOTES = [
    "Validation pilots used the first labeled validation records up to the stated limit.",
    "The weighted corrosion serving run used 396 actual training images over five epochs "
    "with a cap of 512. Its budget differs from the 128-image pilots.",
    "IoU, Dice, precision and recall are macro averages over foreground classes present "
    "in the truth or prediction. Undefined class denominators count as zero for an active "
    "class. Classes absent from both sides have no score.",
    "Latency is a fixed-input CPU forward-pass median, without upload, preprocessing, "
    "overlay generation or browser time. It depends on the machine and run.",
    "Held-out results are shown only for labeled splits that were evaluated. For each "
    "dataset, the checkpoint was selected by validation IoU before measuring test results.",
]


def read_metrics(path: Path) -> dict[str, float]:
    metrics = {}
    for item in path.iterdir() if path.is_dir() else ():
        if not item.is_file():
            continue
        observations = []
        for line in item.read_text(encoding="utf-8").splitlines():
            timestamp, value, step = line.split()
            value = float(value)
            if isfinite(value):
                observations.append((int(step), int(timestamp), value))
        if observations:
            metrics[item.name] = max(observations)[2]
    return metrics


def read_evaluations(tracking_root: Path) -> dict[str, dict]:
    """Read finished local FileStore runs without changing MLflow state."""
    evaluations = {}
    for metadata in sorted(tracking_root.glob("*/*/meta.yaml")):
        run_dir = metadata.parent
        if not run_dir.parent.name.isdecimal():
            continue
        run = yaml.safe_load(metadata.read_text(encoding="utf-8"))
        if run.get("status") != 3 or run.get("lifecycle_stage") != "active":
            continue
        params = {
            item.name: item.read_text(encoding="utf-8").strip()
            for item in (run_dir / "params").glob("*") if item.is_file()
        }
        metrics = read_metrics(run_dir / "metrics")
        split = next(
            (name for name in ("validation", "test") if f"{name}_samples" in params), None
        )
        if not split or f"{split}_mean_iou" not in metrics:
            continue
        evaluations[run_dir.name] = {
            "dataset": params["dataset"],
            "architecture": params["architecture"],
            "variant": "Recorded evaluation",
            "split": split,
            "samples": int(params[f"{split}_samples"]),
            "image_size": int(params["image_size"]) if "image_size" in params else None,
            "mean_iou": metrics[f"{split}_mean_iou"],
            "mean_dice": metrics.get(f"{split}_mean_dice"),
            "precision": metrics.get(f"{split}_precision"),
            "recall": metrics.get(f"{split}_recall"),
            "per_class": {
                name.removeprefix("iou_"): {"iou": value}
                for name, value in metrics.items() if name.startswith("iou_")
            },
            "run_id": run_dir.name,
            "experiment_id": run_dir.parent.name,
            "source": "Local MLflow tracking run",
            "note": "The tracking run does not identify a training checkpoint in its parameters.",
        }
    return evaluations


def collect_results(reports: Path, tracking: Path) -> list[dict]:
    evaluations = read_evaluations(tracking)
    measured = []
    for report in sorted(reports.glob("model_comparison_*.json")):
        document = json.loads(report.read_text(encoding="utf-8"))
        measured.extend(document.get("results", [document]) if isinstance(document, dict)
                        else document)
    rows = []
    observed_runs = set()
    for row in measured or evaluations.values():
        run_id = row.get("run_id")
        if run_id in observed_runs:
            raise ValueError(f"Duplicate report for MLflow run {run_id}.")
        if run_id:
            observed_runs.add(run_id)
        recorded = evaluations.get(run_id, {})
        for key in ("dataset", "architecture", "split", "samples", "mean_iou", "mean_dice"):
            actual, previous = row.get(key), recorded.get(key)
            if actual is None or previous is None:
                continue
            same = abs(actual - previous) <= 0.000001 if isinstance(actual, float) else (
                actual == previous
            )
            if not same:
                raise ValueError(f"Report and MLflow run {run_id} disagree on {key}.")
        per_class = recorded.get("per_class", {}) | row.get("per_class", {})
        result = {key: row[key] if key in row else recorded.get(key) for key in RESULT_FIELDS}
        result["per_class"] = {
            name: {metric: metrics.get(metric) for metric in CLASS_METRICS}
            for name, metrics in sorted(per_class.items())
        }
        rows.append(result)
    return sorted(rows, key=lambda row: (
        row["split"] != "validation",
        list(DATASETS).index(row["dataset"]) if row["dataset"] in DATASETS else len(DATASETS),
        (row["training_samples"] or 0) > 128,
        row["architecture"] != "tiny_unet",
        row["variant"] or "",
        row["run_id"] or "",
    ))


def name(row: dict) -> str:
    dataset = DATASETS.get(row["dataset"], row["dataset"])
    architecture = ARCHITECTURES.get(row["architecture"], row["architecture"])
    variant = row["variant"] or ""
    return f"{dataset} · {architecture}" + (f" · {variant}" if variant else "")


def number(value: int | float | None, pattern: str = "") -> str:
    return format(value, pattern) if value is not None else "—"


def model_table(rows: list[dict]) -> list[str]:
    output = [
        "| Checkpoint | Train images / epochs | Labeled images | Mean IoU | Mean Dice | "
        "Precision | Recall | Parameters | Size KiB | CPU ms |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        size = row["size_bytes"]
        cells = [
            name(row),
            f"{number(row['training_samples'])} / {number(row['epochs'])}",
            number(row["samples"]),
            *(number(row[key], ".6f") for key in ("mean_iou", "mean_dice", "precision", "recall")),
            number(row["parameter_count"], ",d"),
            number(size / 1024 if size is not None else None, ".1f"),
            number(row["latency_ms"], ".3f"),
        ]
        output.append("| " + " | ".join(cells) + " |")
    return output


def supplemental_markdown(supplemental: dict) -> list[str]:
    lines = []
    if cross_validation := supplemental.get("cross_validation"):
        lines.extend([
            "### Internal three-fold corrosion validation", "",
            "| Fold | Train images | Validation images | mIoU | Dice |",
            "| ---: | ---: | ---: | ---: | ---: |",
        ])
        for index, row in enumerate(cross_validation["rows"], 1):
            lines.append(
                f"| {index} | {row['training_samples']} | {row['samples']} | "
                f"{row['mean_iou']:.6f} | {row['mean_dice']:.6f} |"
            )
        means, std = cross_validation["mean"], cross_validation["sample_std"]
        lines.extend([
            "", f"Mean ± sample standard deviation is {means['mean_iou']:.6f} ± "
            f"{std['mean_iou']:.6f} mIoU and {means['mean_dice']:.6f} ± "
            f"{std['mean_dice']:.6f} Dice. These folds use only the source training set.", "",
        ])
    if detection := supplemental.get("detection"):
        lines.extend([
            "### Wall box detection", "",
            "| Model | Test images | Precision | Recall | mAP@.50 | mAP@.50–.95 |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
        ])
        detectors = [(detection, "from scratch")]
        if transfer := supplemental.get("detection_transfer"):
            detectors.append((transfer, "fine-tuned"))
        for row, variant in detectors:
            scores = row["test"]
            lines.append(
                f"| YOLO11n {variant} | {row['images']['test']} | {scores['precision']:.6f} | "
                f"{scores['recall']:.6f} | {scores['map50']:.6f} | {scores['map50_95']:.6f} |"
            )
        lines.extend([
            "", "Detection metrics assess bounding boxes. The segmentation table assesses pixels.",
            "",
        ])
    if versions := supplemental.get("registry"):
        lines.extend([
            "### Registered ONNX comparison versions", "",
            "| Dataset | Architecture | Version | PyTorch CPU ms | ONNX CPU ms | Pixel agreement |",
            "| --- | --- | ---: | ---: | ---: | ---: |",
        ])
        for dataset, rows in versions.items():
            for row in rows:
                lines.append(
                    f"| {DATASETS[dataset]} | {ARCHITECTURES[row['architecture']]} | "
                    f"{row['version']} | {row['pytorch_ms']:.4f} | {row['onnx_ms']:.4f} | "
                    f"{row['pixel_class_agreement']:.2%} |"
                )
        lines.extend(["", "Times are medians from the paired ONNX parity benchmarks.", ""])
    return lines


def model_markdown(results: list[dict], benchmark: dict | None, supplemental: dict) -> str:
    lines = ["### Validation and held-out evaluation", "", *[f"- {note}" for note in NOTES], ""]
    for split, title in [("validation", "Validation"), ("test", "Held-out test")]:
        rows = [row for row in results if row["split"] == split]
        lines.extend([f"**{title}**", ""])
        lines.extend(model_table(rows) if rows else ["No measured results for this split."])
        lines.append("")
    if benchmark:
        size = benchmark["image_size"]
        lines.extend([
            "### Runtime parity and timing", "",
            f"{benchmark['runtime']}. {benchmark['input']} at {size} × {size}. "
            f"{benchmark['warmup_runs']} warmups and {benchmark['timed_runs']} timed passes.",
            "",
            "| PyTorch median ms | ONNX Runtime median ms | Pixel class agreement |",
            "| ---: | ---: | ---: |",
            f"| {benchmark['pytorch_ms']:.3f} | {benchmark['onnx_ms']:.3f} | "
            f"{benchmark['pixel_class_agreement']:.2%} |",
            "",
            "Agreement compares runtimes on the benchmark input. Performance depends on "
            "the machine and configuration.",
            "",
        ])
    lines.extend(supplemental_markdown(supplemental))
    lines.extend(["### Per-class results", ""])
    for row in results:
        if not row["per_class"]:
            continue
        title = f"{name(row)} ({row['split']})"
        lines.extend([
            "<details>", f"<summary>{title}</summary>", "",
            "| Label | IoU | Dice | Precision | Recall |",
            "| --- | ---: | ---: | ---: | ---: |",
        ])
        for label, scores in row["per_class"].items():
            values = [label, *(number(scores.get(key), ".6f") for key in CLASS_METRICS)]
            lines.append("| " + " | ".join(values) + " |")
        lines.extend(["", "</details>", ""])
    lines.extend(["### Evidence", ""])
    for row in results:
        training = f" Training run `{row['train_run_id']}`." if row["train_run_id"] else ""
        evaluation = f" Evaluation run `{row['run_id']}`." if row["run_id"] else ""
        lines.append(f"- {name(row)} ({row['split']}). {row['source']}.{training}{evaluation}")
    return "\n".join(lines).rstrip()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readme", type=Path, default=ROOT / "README.md")
    parser.add_argument("--reports", type=Path, default=ROOT / "reports")
    parser.add_argument("--tracking", type=Path, default=ROOT / "mlruns")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    results = collect_results(args.reports, args.tracking)
    if not results:
        parser.error("No measured results found in reports or the local MLflow FileStore.")
    benchmark_path = args.reports / "onnx_corrosion.json"
    benchmark = None
    if benchmark_path.exists():
        report = json.loads(benchmark_path.read_text(encoding="utf-8"))
        benchmark = {key: report[key] for key in BENCHMARK_FIELDS}
    supplemental = {
        key: json.loads(path.read_text(encoding="utf-8"))
        for key, filename in (
            ("cross_validation", "corrosion_cross_validation.json"),
            ("detection", "walls_detection.json"), ("registry", "registry_comparison.json"),
            ("detection_transfer", "walls_detection_transfer.json"),
        )
        if (path := args.reports / filename).is_file()
    }
    snapshot = {
        "schema_version": 1, "results": results, "notes": NOTES, "benchmark": benchmark,
        **supplemental,
    }
    snapshot_path = args.reports / "model_results.json"
    snapshot_text = json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n"
    readme = args.readme.read_text(encoding="utf-8")
    if (
        readme.count(START) != 1
        or readme.count(END) != 1
        or readme.index(START) > readme.index(END)
    ):
        parser.error("The README needs one ordered pair of results markers.")
    results_markdown = model_markdown(results, benchmark, supplemental)
    readme_text = f"{readme.split(START)[0]}{START}\n\n{results_markdown}\n\n{END}"
    readme_text += readme.split(END)[1]
    if args.check:
        if readme_text != readme or not snapshot_path.exists() or (
            snapshot_text != snapshot_path.read_text(encoding="utf-8")
        ):
            parser.exit(1, "The README or developer snapshot needs regeneration.\n")
        print(f"Verified {len(results)} measured rows in both outputs.")
        return
    args.reports.mkdir(parents=True, exist_ok=True)
    args.readme.write_text(readme_text, encoding="utf-8")
    snapshot_path.write_text(snapshot_text, encoding="utf-8")
    print(f"Rendered {len(results)} measured rows to the README and developer snapshot.")


if __name__ == "__main__":
    main()
