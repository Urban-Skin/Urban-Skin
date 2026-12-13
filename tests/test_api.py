import base64
from io import BytesIO
from pathlib import Path

import pytest
import torch
from fastapi.testclient import TestClient
from PIL import ExifTags, Image

from backend.app.main import app, service
from urban_skin.models.export_onnx import export
from urban_skin.models.segmentation import TinyUNet

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolate_model_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "model_path", Path("__missing_test_model__.onnx"))
    monkeypatch.setattr(service, "_model_cache", {})


def test_health_reports_explicit_untrained_state() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["model_loaded"] is False


def test_model_metadata_is_typed_and_documented() -> None:
    response = client.get("/model/metadata")
    assert response.status_code == 200
    assert response.json()["task"] == "semantic segmentation"


def test_predict_returns_service_unavailable_without_weights() -> None:
    response = client.post(
        "/predict",
        files={"image": ("road.jpg", b"not-an-image", "image/jpeg")},
    )
    assert response.status_code == 503
    assert "No trained checkpoint" in response.json()["detail"]


@pytest.mark.parametrize("orientation, expected_size", [(1, (30, 20)), (6, (20, 30))])
def test_visualize_returns_class_colored_overlay(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    orientation: int,
    expected_size: tuple[int, int],
) -> None:
    checkpoint_path = tmp_path / "tiny-test.pt"
    torch.manual_seed(7)
    model = TinyUNet(number_of_classes=2)
    torch.save(
        {
            "model_state": model.state_dict(),
            "number_of_classes": 2,
            "classes": ["Crack"],
            "architecture": "tiny_unet",
            "image_size": 16,
            "dataset": "dacl10k",
        },
        checkpoint_path,
    )
    monkeypatch.setattr(service, "model_path", checkpoint_path)
    image = BytesIO()
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = orientation
    Image.new("RGB", (30, 20), (120, 80, 60)).save(image, format="JPEG", exif=exif)

    response = client.post(
        "/predict/visualize",
        files={"image": ("photo.jpg", image.getvalue(), "image/jpeg")},
    )

    assert response.status_code == 200
    prediction = response.json()
    assert prediction["filename"] == "photo.jpg"
    media_type, encoded = prediction["overlay_data_url"].split(",", maxsplit=1)
    assert media_type == "data:image/jpeg;base64"
    with Image.open(BytesIO(base64.b64decode(encoded))) as overlay:
        assert overlay.format == "JPEG"
        assert overlay.size == expected_size


def test_dacl10k_prediction_abstains_on_confident_background(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    checkpoint_path = tmp_path / "background.pt"
    checkpoint_path.touch()
    monkeypatch.setattr(service, "model_path", checkpoint_path)
    model = TinyUNet(number_of_classes=2).eval()
    with torch.no_grad():
        model.head.weight.zero_()
        model.head.bias.copy_(torch.tensor([8.0, -8.0]))
    service._model_cache["dacl10k"] = (model, 16, ["Crack"], {})

    image = BytesIO()
    Image.new("RGB", (20, 20)).save(image, format="PNG")
    response = client.post(
        "/predict", files={"image": ("bridge.png", image.getvalue(), "image/png")},
    )

    assert response.status_code == 200
    prediction = response.json()
    assert prediction["mean_confidence"] > 0.99
    assert prediction["uncertain"] is True
    assert prediction["condition_score"] is None
    assert prediction["priority"] is None


def test_exported_onnx_checkpoint_preserves_predictions(tmp_path, monkeypatch) -> None:
    pytest.importorskip("onnx")
    pytest.importorskip("onnxruntime")
    checkpoint = tmp_path / "parity.pt"
    onnx_path = tmp_path / "parity.onnx"
    torch.manual_seed(27)
    torch.save(
        {
            "model_state": TinyUNet(number_of_classes=2).state_dict(),
            "number_of_classes": 2,
            "classes": ["Crack"],
            "image_size": 16,
        },
        checkpoint,
    )
    benchmark = export(checkpoint, "dacl10k", onnx_path)
    assert benchmark["pixel_class_agreement"] == 1.0
    image = BytesIO()
    Image.new("RGB", (25, 20), (60, 100, 120)).save(image, format="PNG")
    uploads = {"image": ("sample.png", image.getvalue(), "image/png")}

    monkeypatch.setattr(service, "model_path", checkpoint)
    expected = client.post("/predict/visualize", files=uploads)
    assert expected.status_code == 200

    service._model_cache.clear()
    monkeypatch.setattr(service, "model_path", onnx_path)
    meta = client.get("/model/metadata")
    assert meta.status_code == 200
    assert meta.json()["runtime"] == "ONNX Runtime"
    exported = client.post("/predict/visualize", files=uploads)
    assert exported.status_code == 200
    for key in ("class_percentages", "overlay_data_url", "priority", "condition_score"):
        assert exported.json()[key] == expected.json()[key]

    service._model_cache.clear()
    onnx_path.write_bytes(b"invalid ONNX file")
    assert client.get("/model/metadata").status_code == 503


@pytest.mark.parametrize("endpoint", ["/analyze", "/predict/batch"])
@pytest.mark.parametrize("include_overlay", [False, True])
def test_batch_prediction_returns_per_class_inspection_summary(
    endpoint: str,
    include_overlay: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    checkpoint_path = tmp_path / "tiny-test.pt"
    torch.manual_seed(7)
    model = TinyUNet(number_of_classes=2)
    torch.save(
        {
            "model_state": model.state_dict(),
            "number_of_classes": 2,
            "classes": ["Crack"],
            "architecture": "tiny_unet",
            "image_size": 16,
            "dataset": "dacl10k",
        },
        checkpoint_path,
    )
    monkeypatch.setattr(service, "model_path", checkpoint_path)
    image = BytesIO()
    Image.new("RGB", (20, 20), (120, 80, 60)).save(image, format="PNG")

    response = client.post(
        endpoint,
        data={
            "dataset": "dacl10k",
            "area_name": "North bridge",
            "include_overlay": str(include_overlay).lower(),
        },
        files=[
            ("images", ("photo-a.png", image.getvalue(), "image/png")),
            ("images", ("photo-b.png", image.getvalue(), "image/png")),
            ("images", ("notes.txt", b"not an image", "text/plain")),
        ],
    )

    assert response.status_code == 200
    result = response.json()
    assert result["image_count"] == 2
    assert result["area_name"] == "North bridge"
    assert len(result["ranked_photos"]) == 2
    assert "Crack" in result["average_class_percentages"]
    assert 0 <= result["average_affected_area_percent"] <= 100
    if include_overlay:
        assert all(
            photo["overlay_data_url"].startswith("data:image/jpeg;base64,")
            for photo in result["ranked_photos"]
        )
    else:
        assert all(photo["overlay_data_url"] is None for photo in result["ranked_photos"])
    assert result["errors"] == [
        {
            "filename": "notes.txt",
            "detail": "Only JPEG, PNG, and WebP images are accepted.",
        }
    ]
