"""Export and register every measured candidate, leaving the serving champion in place."""

import argparse
import json
from pathlib import Path

from scripts.model_pipeline import DATASETS, write_json
from scripts.register_model import register
from urban_skin.models.export_onnx import export


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=(*DATASETS, "all"), default="all")
    parser.add_argument("--work-dir", type=Path, default=Path("artifacts/pipeline/comparison"))
    args = parser.parse_args()
    root = args.work_dir
    evidence = Path("reports/registry_comparison.json")
    existing = json.loads(evidence.read_text(encoding="utf-8")) if evidence.exists() else {}
    for dataset in DATASETS if args.dataset == "all" else (args.dataset,):
        directory = root / dataset
        results = json.loads((directory / "eval" / "results.json").read_text(encoding="utf-8"))
        rows = [row for row in results["results"] if row["split"] == "validation"]
        best = max(rows, key=lambda row: row["mean_iou"])
        versions = []
        for row in rows:
            source = directory / "train" / row["checkpoint"]
            target = directory / "exports" / f"{source.stem}-{row['checkpoint_sha256'][:12]}.onnx"
            benchmark = export(source, dataset, target)
            name = f"urban-skin-{dataset}"
            version = register(
                target, Path("artifacts/urban_skin_registry.db"), name,
                "candidate" if row == best and row["mean_iou"] > 0 else None, row["run_id"],
            )
            print(f"{name} v{version}: {row['architecture']}", flush=True)
            versions.append(benchmark | {
                "model_name": name, "version": version, "onnx": str(target),
                "validation_run": row["run_id"],
            })
        existing[dataset] = versions
        write_json(evidence, existing)


if __name__ == "__main__":
    main()
