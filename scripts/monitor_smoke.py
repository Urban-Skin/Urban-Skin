"""Exercise monitoring with the real corrosion ONNX and deliberately shifted public inputs."""

import io
import re
import statistics
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image, ImageEnhance

from backend.app.main import app
from backend.app.services import inference_service
from scripts.model_pipeline import write_json


def main():
    inference_service.model_paths["corrosion"] = Path("models/corrosion_tiny_unet_weighted.onnx")
    client = TestClient(app)
    latencies = []
    sample = Path("frontend/public/samples/steel-1-original.jpg")
    with Image.open(sample) as image:
        for index in range(24):
            edited = ImageEnhance.Brightness(image).enhance(0.08 + index / 200)
            payload = io.BytesIO()
            edited.save(payload, format="JPEG")
            response = client.post("/predict?dataset=corrosion", files={
                "image": ("controlled-sample.jpg", payload.getvalue(), "image/jpeg"),
            })
            response.raise_for_status()
            latencies.append(response.json()["latency_ms"])
    bad = client.post("/predict?dataset=corrosion", files={
        "image": ("invalid.jpg", b"invalid image", "image/jpeg"),
    })
    if bad.status_code != 400:
        raise RuntimeError(f"Invalid input returned HTTP {bad.status_code}, expected HTTP 400.")
    response = client.get("/metrics")
    response.raise_for_status()
    values = {}
    for key in ("drift_window_images", "input_drift", "prediction_drift", "memory_bytes"):
        values[key] = float(re.search(rf"^urban_skin_{key}\s+(\S+)", response.text, re.M)[1])
    if values["drift_window_images"] != 24 or values["input_drift"] <= 0.25:
        raise RuntimeError(f"Controlled shift did not produce the expected evidence: {values}")
    write_json(Path("reports/monitoring_smoke.json"), {
        "scenario": "24 controlled darkened variants of one public corrosion demo image",
        "runtime": "ONNX Runtime CPU", "successes": len(latencies),
        "invalid_payload_http_status": bad.status_code, "median_ms": statistics.median(latencies),
        **values,
    })


if __name__ == "__main__":
    main()
