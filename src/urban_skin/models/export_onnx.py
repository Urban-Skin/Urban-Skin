"""Export an existing segmentation checkpoint and compare CPU runtimes."""

import argparse
import hashlib
import io
import json
import platform
import statistics
import time
from pathlib import Path

import numpy as np

from .checkpoints import load_checkpoint


def export(checkpoint_path: Path, dataset: str, output: Path, manifest: Path | None = None):
    import onnx
    import onnxruntime as ort
    import torch

    if output.suffix.lower() != ".onnx" or output.resolve() == checkpoint_path.resolve():
        raise ValueError("Choose a separate .onnx output path.")
    torch.set_num_threads(1)
    model, classes, checkpoint = load_checkpoint(checkpoint_path, dataset, manifest)
    size = checkpoint["image_size"]
    image = np.random.default_rng(42).random((1, 3, size, size), dtype=np.float32)
    tensor = torch.from_numpy(image)
    buffer = io.BytesIO()
    with torch.inference_mode():
        torch.onnx.export(
            model, tensor, buffer, input_names=["image"], output_names=["logits"],
            opset_version=17, dynamo=False,
        )
    artifact = onnx.load_model_from_string(buffer.getvalue())
    metadata = {
        "dataset": dataset,
        "classes": json.dumps(classes),
        "architecture": checkpoint.get("architecture", "tiny_unet"),
        "model_version": str(checkpoint.get("model_version", checkpoint_path.stem)),
        "checkpoint_sha256": hashlib.sha256(checkpoint_path.read_bytes()).hexdigest(),
    }
    onnx.helper.set_model_props(artifact, metadata)
    onnx.checker.check_model(artifact)
    model_bytes = artifact.SerializeToString()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(model_bytes, options, providers=["CPUExecutionProvider"])

    def torch_logits():
        with torch.inference_mode():
            return model(tensor).numpy()

    def onnx_logits():
        return session.run(["logits"], {"image": image})[0]

    expected, actual = torch_logits(), onnx_logits()
    np.testing.assert_allclose(actual, expected, rtol=1e-4, atol=1e-5)
    agreement = float(np.mean(expected.argmax(axis=1) == actual.argmax(axis=1)))
    for _ in range(5):
        torch_logits()
        onnx_logits()

    def latency(run):
        samples = []
        for _ in range(30):
            started = time.perf_counter()
            run()
            samples.append((time.perf_counter() - started) * 1000)
        return round(statistics.median(samples), 4)

    benchmark = {
        "dataset": dataset,
        "architecture": metadata["architecture"],
        "checkpoint": checkpoint_path.name,
        "checkpoint_sha256": metadata["checkpoint_sha256"],
        "runtime": f"{platform.system()} {platform.machine()}, 1 CPU thread per runtime",
        "image_size": size,
        "warmup_runs": 5,
        "timed_runs": 30,
        "pytorch_version": str(torch.__version__),
        "onnxruntime_version": ort.__version__,
        "pytorch_ms": latency(torch_logits),
        "onnx_ms": latency(onnx_logits),
        "pixel_class_agreement": agreement,
        "largest_logit_difference": float(np.max(np.abs(expected - actual))),
        "input": "Seeded random input, batch size 1, forward pass only",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(model_bytes)
    return benchmark


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--benchmark-report", type=Path)
    args = parser.parse_args()
    result = export(args.checkpoint, args.dataset, args.output, args.manifest)
    rendered = json.dumps(result, indent=2) + "\n"
    if args.benchmark_report:
        args.benchmark_report.parent.mkdir(parents=True, exist_ok=True)
        args.benchmark_report.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
