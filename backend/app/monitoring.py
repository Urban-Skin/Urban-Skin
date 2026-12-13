"""Aggregate runtime and drift signals without storing inspection images."""

import json
import logging
from collections import deque
from functools import lru_cache
from pathlib import Path
from threading import Lock

import psutil
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram

registry = CollectorRegistry()
logger = logging.getLogger("uvicorn.error")
predictions = Counter(
    "urban_skin_predictions", "Processed images by dataset and outcome",
    ("dataset", "outcome"), registry=registry,
)
inference = Histogram(
    "urban_skin_inference_seconds", "Forward pass including class selection",
    ("dataset",), buckets=(.005, .01, .025, .05, .1, .25, .5, 1, 5), registry=registry,
)
confidence = Histogram(
    "urban_skin_prediction_confidence", "Mean pixel confidence per image",
    ("dataset",), buckets=(.25, .5, .65, .75, .85, .95, 1), registry=registry,
)
memory = Gauge("urban_skin_memory_bytes", "API resident memory", registry=registry)
cpu = Gauge("urban_skin_cpu_seconds_total", "API cumulative CPU seconds", registry=registry)
count = Gauge(
    "urban_skin_drift_window_images", "Comparable images in the window", registry=registry,
)
prediction_drift = Gauge(
    "urban_skin_prediction_drift", "Total variation of predicted pixel classes", registry=registry,
)
input_drift = Gauge(
    "urban_skin_input_drift", "Total variation of image brightness buckets", registry=registry,
)
recent = deque(maxlen=200)
lock = Lock()
process = psutil.Process()


@lru_cache(maxsize=1)
def reference():
    path = Path("reports/monitoring_reference.json")
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def distance(reference_fractions, current_fractions):
    return sum(abs(a - b) for a, b in zip(reference_fractions, current_fractions)) / 2


def record(dataset, version, digest, elapsed, mean_confidence, percentages, brightness):
    predictions.labels(dataset, "ok").inc()
    inference.labels(dataset).observe(elapsed / 1000)
    confidence.labels(dataset).observe(mean_confidence)
    logger.info(json.dumps({
        "event": "prediction", "dataset": dataset, "version": version,
        "inference_ms": round(elapsed, 3), "mean_confidence": round(mean_confidence, 4),
    }))
    baseline = reference()
    matches = digest and digest == baseline.get("checkpoint_sha256")
    if matches and dataset == baseline.get("dataset"):
        foreground = [percentages.get(label, 0) / 100 for label in baseline["classes"][1:]]
        fractions = [max(0, 1 - sum(foreground)), *foreground]
        bucket = min(int(brightness * 4), 3)
        with lock:
            recent.append((fractions, bucket))


def record_failure(dataset, status):
    predictions.labels(dataset, f"error_{status}").inc()
    logger.warning(json.dumps({"event": "prediction_error", "dataset": dataset, "status": status}))


def refresh():
    times = process.cpu_times()
    cpu.set(times.user + times.system)
    memory.set(process.memory_info().rss)
    with lock:
        rows = list(recent)
    count.set(len(rows))
    if len(rows) >= 20:
        baseline = reference()
        fractions = [sum(values) / len(rows) for values in zip(*(row[0] for row in rows))]
        buckets = [sum(row[1] == i for row in rows) / len(rows) for i in range(4)]
        prediction_drift.set(distance(baseline["prediction_fractions"], fractions))
        input_drift.set(distance(baseline["brightness_fractions"], buckets))
