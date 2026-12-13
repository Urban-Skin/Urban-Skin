"""Local PyTorch and ONNX inference for Urban Skin segmentation models."""

from __future__ import annotations

import base64
import colorsys
import hashlib
import io
import json
import os
import time
from pathlib import Path

import numpy as np
from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps

from urban_skin.decision.health import (
    LOW_CONFIDENCE_THRESHOLD,
    condition_score,
    explain_prediction,
    has_required_damage_evidence,
    priority,
    visible_damage_percentages,
)
from urban_skin.models.checkpoints import load_checkpoint, manifest_classes

from .schemas import ModelMetadata, PredictionResponse

DATASETS = ("dacl10k", "walls", "facade", "corrosion", "floodnet")
DEFAULT_MODEL_PATHS = {
    "walls": "models/walls_tiny_unet_weighted.pt",
    "facade": "models/facade_tiny_unet_weighted.pt",
    "corrosion": "models/corrosion_tiny_unet_weighted.pt",
    "floodnet": "models/floodnet_tiny_unet.pt",
}


def overlay_color(class_id: int) -> tuple[int, int, int]:
    hue = (class_id * 0.618033988749895) % 1
    red, green, blue = colorsys.hsv_to_rgb(hue, 0.75, 0.95)
    return int(red * 255), int(green * 255), int(blue * 255)


class InferenceService:
    def __init__(self) -> None:
        self.model_path = Path(
            os.getenv("MODEL_PATH", "models/dacl10k_tiny_unet_weighted.pt")
        )
        self.model_version = os.getenv("MODEL_VERSION", "dacl10k-weighted")
        self.model_paths = {
            "dacl10k": self.model_path,
            **{
                dataset: Path(
                    os.getenv(
                        f"{dataset.upper()}_MODEL_PATH",
                        DEFAULT_MODEL_PATHS[dataset],
                    )
                )
                for dataset in DEFAULT_MODEL_PATHS
            },
        }
        self._model_cache: dict[str, tuple[object, int, list[str], dict[str, object]]] = {}

    def _validate_dataset(self, dataset: str) -> None:
        if dataset not in DATASETS:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Unknown dataset {dataset!r}. Choose from {', '.join(DATASETS)}.",
            )

    def _model_path_for(self, dataset: str) -> Path:
        self._validate_dataset(dataset)
        if dataset == "dacl10k":
            return self.model_path
        return self.model_paths[dataset]

    @property
    def model_loaded(self) -> bool:
        return self._model_path_for("dacl10k").is_file()

    def _load_model(
        self, dataset: str
    ) -> tuple[object, int, list[str], dict[str, object]]:
        if dataset in self._model_cache:
            return self._model_cache[dataset]
        model_path = self._model_path_for(dataset)
        if not model_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"No trained checkpoint is configured for {dataset}.",
            )
        suffix = model_path.suffix.lower()
        if suffix == ".pt":
            import torch

            torch.set_num_threads(min(8, max(1, os.cpu_count() or 1)))
            model, classes, checkpoint = load_checkpoint(model_path, dataset)
            size = checkpoint["image_size"]
            with torch.inference_mode():
                model(torch.zeros(1, 3, size, size))
            loaded = (model, size, classes, checkpoint)
        elif suffix == ".onnx":
            loaded = self._load_onnx_model(model_path, dataset)
        else:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail="Use a .pt or an Urban Skin .onnx checkpoint.",
            )
        if suffix == ".pt":
            loaded[3]["checkpoint_sha256"] = hashlib.sha256(model_path.read_bytes()).hexdigest()
        self._model_cache[dataset] = loaded
        return loaded

    @staticmethod
    def _load_onnx_model(path: Path, dataset: str):
        try:
            import onnxruntime as ort
        except ImportError as exc:
            raise HTTPException(503, "Install ONNX Runtime to serve this checkpoint.") from exc

        options = ort.SessionOptions()
        options.intra_op_num_threads = min(8, max(1, os.cpu_count() or 1))
        options.inter_op_num_threads = 1
        try:
            session = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
            metadata = session.get_modelmeta().custom_metadata_map
            classes = json.loads(metadata["classes"])
            (input_node,) = session.get_inputs()
            (output_node,) = session.get_outputs()
            size = input_node.shape[-1]
            if (
                metadata["dataset"] != dataset
                or not isinstance(classes, list)
                or not all(isinstance(name, str) for name in classes)
                or not isinstance(size, int)
                or size < 1
                or input_node.name != "image"
                or output_node.name != "logits"
                or input_node.shape != [1, 3, size, size]
                or output_node.shape != [1, len(classes) + 1, size, size]
            ):
                raise ValueError("Invalid Urban Skin model metadata.")
        except Exception as exc:
            raise HTTPException(503, "The configured ONNX model could not be loaded.") from exc
        return session, size, classes, metadata

    def metadata(self, dataset: str = "dacl10k") -> ModelMetadata:
        model_path = self._model_path_for(dataset)
        classes = []
        architecture = "PyTorch segmentation model"
        suffix = model_path.suffix.lower()
        ready = model_path.is_file() and suffix in {".pt", ".onnx"}
        if ready:
            _, _, classes, checkpoint = self._load_model(dataset)
            architecture = checkpoint.get("architecture", "tiny_unet")
        else:
            classes = manifest_classes(dataset)
        return ModelMetadata(
            name=f"urban-skin-{dataset}",
            architecture=architecture,
            task="semantic segmentation",
            model_loaded=ready,
            model_version=self.model_version if dataset == "dacl10k" else model_path.stem,
            classes=["background", *classes],
            runtime="ONNX Runtime" if suffix == ".onnx" else "PyTorch",
        )

    def validation_metrics(self, dataset: str) -> dict[str, float]:
        if dataset != "corrosion":
            return {}
        path = self._model_path_for(dataset)
        report = Path("reports/model_comparison_corrosion_weighted.json")
        if not report.is_file() or not path.is_file():
            return {}
        try:
            row = json.loads(report.read_text(encoding="utf-8"))
            if path.suffix.lower() == ".onnx":
                digest = self._load_model(dataset)[3].get("checkpoint_sha256")
            else:
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest and digest == row.get("checkpoint_sha256"):
                return {
                    key: float(row[key]) for key in ("mean_iou", "mean_dice", "precision", "recall")
                    if isinstance(row.get(key), (int, float))
                }
        except (OSError, ValueError):
            pass
        return {}

    async def predict(
        self,
        image: UploadFile,
        dataset: str = "dacl10k",
        include_overlay: bool = False,
        criticality: float = 1.0,
    ) -> PredictionResponse:
        from .monitoring import record_failure

        try:
            return await self._predict(image, dataset, include_overlay, criticality)
        except HTTPException as exc:
            record_failure(dataset if dataset in DATASETS else "invalid", exc.status_code)
            raise
        except Exception:
            record_failure(dataset if dataset in DATASETS else "invalid", 500)
            raise

    async def _predict(
        self, image: UploadFile, dataset: str, include_overlay: bool, criticality: float,
    ) -> PredictionResponse:
        from .monitoring import record

        model_path = self._model_path_for(dataset)
        if not model_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"No trained checkpoint is configured for {dataset}.",
            )
        if image.content_type not in {"image/jpeg", "image/png", "image/webp"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only JPEG, PNG, and WebP images are accepted.",
            )
        contents = await image.read()
        try:
            with Image.open(io.BytesIO(contents)) as decoded:
                original = ImageOps.exif_transpose(decoded).convert("RGB")
        except (OSError, Image.DecompressionBombError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded file is not a valid image.",
            ) from exc

        model, image_size, classes, checkpoint = self._load_model(dataset)
        resized = original.resize((image_size, image_size), Image.Resampling.BILINEAR)
        image_array = np.asarray(resized, dtype=np.float32) / 255.0
        batch = np.ascontiguousarray(image_array.transpose(2, 0, 1)[None])
        started = time.perf_counter()
        if model_path.suffix.lower() == ".onnx":
            logits = model.run(["logits"], {"image": batch})[0]
            prediction = logits.argmax(axis=1)[0]
            shifted = logits - logits.max(axis=1, keepdims=True)
            predicted_confidence = float(np.reciprocal(np.exp(shifted).sum(axis=1)).mean())
        else:
            import torch

            with torch.inference_mode():
                logits = model(torch.from_numpy(batch))
                prediction = logits.argmax(dim=1)[0].numpy()
                predicted_confidence = float(logits.softmax(dim=1).max(dim=1).values.mean().item())
        latency_ms = (time.perf_counter() - started) * 1000
        total_pixels = prediction.size
        class_percentages = {
            class_name: round(float((prediction == class_id).sum() / total_pixels * 100), 4)
            for class_id, class_name in enumerate(classes, start=1)
        }
        condition_classes = self._condition_classes(dataset, classes)
        damage_class_percentages = visible_damage_percentages(
            {name: class_percentages[name] for name in condition_classes}
        )
        damage_percent = round(sum(damage_class_percentages.values()), 4)
        affected_area_percent = round(
            sum(class_percentages.values()),
            4,
        )
        overlay_data_url = (
            self._create_overlay_data_url(original, prediction, len(classes))
            if include_overlay
            else None
        )
        score = None
        priority_label = None
        has_required_evidence = has_required_damage_evidence(dataset, damage_percent)
        if (
            condition_classes
            and has_required_evidence
            and predicted_confidence >= LOW_CONFIDENCE_THRESHOLD
        ):
            if dataset == "corrosion":
                severity_weights = {
                    name: (
                        3 if "severe" in name.lower() else 2 if "poor" in name.lower() else 1
                    )
                    for name in damage_class_percentages
                }
                severity_fraction = sum(
                    damage_class_percentages[name] * severity_weights[name]
                    for name in damage_class_percentages
                ) / 300
                score = condition_score(severity_fraction, confidence=predicted_confidence)
            else:
                score = condition_score(
                    damage_percent / 100,
                    confidence=predicted_confidence,
                )
            priority_label = priority(score, criticality=criticality)
        severity, explanation, uncertain = explain_prediction(
            damage_percent,
            predicted_confidence,
            priority_label,
            has_damage_classes=bool(condition_classes),
            has_required_evidence=has_required_evidence,
        )
        version = str(checkpoint.get("model_version", model_path.stem))
        record(
            dataset, version, checkpoint.get("checkpoint_sha256"), latency_ms,
            predicted_confidence, class_percentages, float(image_array.mean()),
        )
        return PredictionResponse(
            filename=image.filename or "upload",
            dataset=dataset,
            model_version=version,
            latency_ms=round(latency_ms, 3),
            detections=[],
            class_percentages=class_percentages,
            damage_class_percentages=damage_class_percentages,
            damage_percent=damage_percent,
            affected_area_percent=affected_area_percent,
            mean_confidence=round(predicted_confidence, 4),
            condition_score=score,
            priority=priority_label,
            severity=severity,
            explanation=explanation,
            uncertain=uncertain,
            overlay_data_url=overlay_data_url,
        )

    @staticmethod
    def _create_overlay_data_url(
        original: Image.Image, prediction: np.ndarray, class_count: int
    ) -> str:
        max_side = 1024
        scale = min(1.0, max_side / max(original.size))
        size = (
            max(1, round(original.width * scale)),
            max(1, round(original.height * scale)),
        )
        base = original.resize(size, Image.Resampling.BILINEAR)
        mask = Image.fromarray(prediction.astype(np.uint8)).resize(
            size, Image.Resampling.NEAREST
        )
        base_array = np.asarray(base, dtype=np.uint8).copy()
        mask_array = np.asarray(mask, dtype=np.uint8)
        palette = np.zeros((class_count + 1, 3), dtype=np.uint8)
        for class_id in range(1, class_count + 1):
            palette[class_id] = overlay_color(class_id)
        foreground = mask_array > 0
        if foreground.any():
            colored = palette[mask_array[foreground]]
            base_array[foreground] = (
                0.55 * base_array[foreground] + 0.45 * colored
            ).astype(np.uint8)
        output = io.BytesIO()
        Image.fromarray(base_array).save(output, format="JPEG", quality=86, optimize=True)
        encoded = base64.b64encode(output.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{encoded}"

    @staticmethod
    def _condition_classes(dataset: str, classes: list[str]) -> list[str]:
        if dataset == "facade":
            return []
        if dataset == "dacl10k":
            damage_keywords = (
                "crack",
                "cavity",
                "efflorescence",
                "rebar",
                "graffiti",
                "hollow",
                "rockpocket",
                "rust",
                "spall",
                "corrosion",
                "weathering",
                "wetspot",
            )
            return [
                name for name in classes if any(word in name.lower() for word in damage_keywords)
            ]
        if dataset == "floodnet":
            relevant = {"building-flooded", "road-flooded", "water"}
            return [name for name in classes if name in relevant]
        return classes
