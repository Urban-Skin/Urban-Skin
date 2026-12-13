"""Inspect the DVC pipeline and register validated corrosion candidates in Prefect."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from prefect import flow, get_run_logger, task

WORK = Path("artifacts/pipeline/dvc/corrosion")


def python(*args):
    interpreter = Path(os.getenv("URBAN_SKIN_PYTHON", sys.executable)).resolve()
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PATH"] = os.pathsep.join((str(interpreter.parent), env["PATH"]))
    result = subprocess.run(
        [str(interpreter), "-m", *args], env=env, check=True, capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    return result.stdout.strip()


@task(retries=2, retry_delay_seconds=3)
def ingest(pull_data: bool):
    if pull_data:
        get_run_logger().info(python("dvc", "pull", "--allow-missing"))
    if not Path("data/Corrosion Condition State Semantic Segmentation Dataset").is_dir():
        raise FileNotFoundError("Restore the corrosion dataset or configure a DVC remote first.")


@task
def data_or_drift(force: bool, metrics_url: str):
    status = json.loads(python("dvc", "status", "evaluate", "--json"))
    cooldown = WORK / "last_drift_training"
    if force or status:
        return {"needed": True, "drift": False, "force": force}
    try:
        with urlopen(metrics_url, timeout=4) as response:
            metrics = response.read(1_000_000).decode("utf-8")
    except (OSError, URLError) as exc:
        get_run_logger().warning("Prediction metrics unavailable: %s", exc)
        return {"needed": False, "drift": False, "force": False}
    values = re.findall(r"^urban_skin_(?:prediction|input)_drift\s+([0-9.eE+\-]+)", metrics, re.M)
    recently_trained = (
        cooldown.is_file() and time.time() - float(cooldown.read_text()) < 86400
    )
    drift = bool(values and max(map(float, values)) > 0.25 and not recently_trained)
    return {"needed": drift, "drift": drift, "force": drift}


@task(retries=1, retry_delay_seconds=5)
def preprocess():
    get_run_logger().info(python("dvc", "repro", "prepare"))


@task
def train(force: bool):
    flags = ("--force", "--single-item", "--no-run-cache") if force else ()
    get_run_logger().info(python("dvc", "repro", "train", *flags))


@task
def evaluate():
    get_run_logger().info(python("dvc", "repro", "evaluate"))
    result = json.loads((WORK / "eval" / "results.json").read_text(encoding="utf-8"))
    return max(result["results"], key=lambda row: row["mean_iou"])


@task(retries=1, retry_delay_seconds=5)
def register_candidate(result: dict):
    checkpoint = WORK / "train" / result["checkpoint"]
    if result["mean_iou"] <= 0:
        raise ValueError("Candidate must demonstrate foreground overlap before registration.")
    export = WORK / "exports" / f"{checkpoint.stem}-{result['checkpoint_sha256'][:12]}.onnx"
    get_run_logger().info(python(
        "urban_skin.models.export_onnx", "--dataset", "corrosion", "--checkpoint", str(checkpoint),
        "--output", str(export), "--benchmark-report", str(export.with_suffix(".json")),
    ))
    get_run_logger().info(python(
        "scripts.register_model", "--model", str(export), "--alias", "candidate",
        "--validation-run", result["run_id"],
    ))
    return str(export)


@flow(name="Urban Skin corrosion lifecycle", log_prints=True)
def lifecycle(
    pull_data: bool = False,
    force: bool = False,
    metrics_url: str = "http://127.0.0.1:8000/metrics",
):
    ingest(pull_data)
    decision = data_or_drift(force, metrics_url)
    if not decision["needed"]:
        get_run_logger().info("DVC is up to date and no drift triggered training.")
        return None
    preprocess()
    train(decision["force"])
    candidate = register_candidate(evaluate())
    if decision["drift"]:
        (WORK / "last_drift_training").write_text(str(time.time()), encoding="utf-8")
    return candidate


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true", help="Keep the hourly schedule running")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--pull-data", action="store_true")
    parser.add_argument("--metrics-url", default="http://127.0.0.1:8000/metrics")
    options = parser.parse_args()
    if options.serve:
        lifecycle.serve(
            name="corrosion-hourly", cron="0 * * * *",
            parameters={"pull_data": options.pull_data, "metrics_url": options.metrics_url},
            limit=1,
        )
    else:
        lifecycle(options.pull_data, options.force, options.metrics_url)
