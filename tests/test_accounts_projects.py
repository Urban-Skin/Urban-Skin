from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
import torch
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from backend.app import auth
from backend.app import projects as project_routes
from backend.app.db.base import Base
from backend.app.db.models import Inspection
from backend.app.db.session import get_db
from backend.app.main import app, service
from backend.app.schemas import PredictionResponse
from urban_skin.decision.health import UNCERTAIN_EXPLANATION, priority
from urban_skin.decision.labels import friendly_label
from urban_skin.models.segmentation import TinyUNet


@pytest.fixture
def api_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    database_path = (tmp_path / "accounts-test.db").as_posix()
    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    test_sessions = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        with test_sessions() as session:
            yield session

    storage_root = tmp_path / "storage"
    monkeypatch.setattr(project_routes, "STORAGE_ROOT", storage_root)
    monkeypatch.setattr(auth, "ADMIN_EMAIL", "")
    auth._login_failures.clear()
    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client, storage_root
    finally:
        app.dependency_overrides.clear()
        auth._login_failures.clear()
        engine.dispose()


def register(client: TestClient, email: str = "owner@example.com") -> dict[str, str]:
    response = client.post(
        "/auth/register",
        json={"email": email, "password": "valid-password-123", "name": "Project Owner"},
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_project(client: TestClient, headers: dict[str, str]) -> str:
    response = client.post(
        "/projects",
        headers=headers,
        json={
            "name": "North bridge",
            "type": "bridge",
            "address": "North district",
            "notes": "Quarterly visual inspection",
            "criticality": "high",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_register_login_and_current_user(api_client) -> None:
    client, _ = api_client
    response = client.post(
        "/auth/register",
        json={
            "email": " Person@Example.com ",
            "password": "valid-password-123",
            "name": "  Riley  ",
        },
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["user"]["email"] == "person@example.com"
    assert payload["user"]["name"] == "Riley"
    assert "password_hash" not in payload["user"]

    headers = {"Authorization": f"Bearer {payload['access_token']}"}
    assert client.get("/auth/me", headers=headers).json()["id"] == payload["user"]["id"]
    login = client.post(
        "/auth/login",
        json={"email": "PERSON@example.com", "password": "valid-password-123"},
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"


def test_login_rate_limit_and_email_validation(api_client) -> None:
    client, _ = api_client
    invalid_email = client.post(
        "/auth/register",
        json={"email": "not-an-email", "password": "valid-password-123", "name": "Riley"},
    )
    assert invalid_email.status_code == 422

    for _ in range(5):
        response = client.post(
            "/auth/login",
            json={"email": "unknown@example.com", "password": "wrong-password"},
        )
        assert response.status_code == 401
    limited = client.post(
        "/auth/login",
        json={"email": "unknown@example.com", "password": "wrong-password"},
    )
    assert limited.status_code == 429
    assert limited.headers["Retry-After"] == "60"


def test_project_crud_and_user_ownership_isolation(api_client) -> None:
    client, _ = api_client
    owner_headers = register(client, "owner@example.com")
    project_id = create_project(client, owner_headers)

    updated = client.patch(
        f"/projects/{project_id}",
        headers=owner_headers,
        json={"name": "North bridge entrance", "criticality": "normal"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "North bridge entrance"

    other_headers = register(client, "other@example.com")
    assert client.get("/projects", headers=other_headers).json() == []
    assert client.get(f"/projects/{project_id}", headers=other_headers).status_code == 404
    assert client.patch(
        f"/projects/{project_id}", headers=other_headers, json={"name": "Stolen"}
    ).status_code == 404

    assert client.get("/projects", headers=owner_headers).json()[0]["id"] == project_id
    assert client.delete(f"/projects/{project_id}", headers=owner_headers).status_code == 204
    assert client.get(f"/projects/{project_id}", headers=owner_headers).status_code == 404


@pytest.mark.parametrize("delete_project", [False, True], ids=["inspection", "project"])
def test_failed_delete_commit_preserves_records_and_photos(
    api_client, monkeypatch: pytest.MonkeyPatch, delete_project: bool
) -> None:
    client, storage_root = api_client
    headers = register(client)
    project_url = f"/projects/{create_project(client, headers)}"

    async def predict_photo(image, dataset, **kwargs):
        return PredictionResponse(filename=image.filename, dataset=dataset,
                                  model_version="test", latency_ms=0)

    monkeypatch.setattr(service, "predict", predict_photo)
    image = BytesIO()
    Image.new("RGB", (24, 16)).save(image, format="PNG")
    response = client.post(
        f"{project_url}/inspections",
        headers=headers,
        files={"images": ("original.png", image.getvalue(), "image/png")},
    )
    assert response.status_code == 201
    inspection = response.json()
    photo = inspection["photos"][0]
    inspection_url = f"{project_url}/inspections/{inspection['id']}"
    delete_url = project_url if delete_project else inspection_url

    def fail_commit(_session):
        raise OperationalError("COMMIT", {}, OSError("injected commit failure"))

    with monkeypatch.context() as patch:
        patch.setattr(Session, "commit", fail_commit)
        with pytest.raises(OperationalError, match="injected commit failure"):
            client.delete(delete_url, headers=headers)

    assert client.get(inspection_url, headers=headers).status_code == 200
    original = client.get(photo["image_url"], headers=headers)
    assert original.status_code == 200
    assert original.content == image.getvalue()
    assert client.get(photo["thumbnail_url"], headers=headers).status_code == 200

    assert client.delete(delete_url, headers=headers).status_code == 204
    assert client.get(inspection_url, headers=headers).status_code == 404
    assert not any(path.is_file() for path in storage_root.rglob("*"))


def test_inspection_stores_photos_and_removes_files(
    api_client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, storage_root = api_client
    headers = register(client)
    project_id = create_project(client, headers)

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
    monkeypatch.setattr(service, "_model_cache", {})
    monkeypatch.setattr(project_routes, "MAX_UPLOAD_BYTES", 1024 * 1024)
    monkeypatch.setattr(project_routes, "MAX_IMAGE_PIXELS", 128 * 128)
    image = BytesIO()
    Image.new("RGB", (32, 24), (120, 80, 60)).save(image, format="PNG")
    jpeg = BytesIO()
    Image.new("RGB", (128, 128), (120, 80, 60)).save(jpeg, format="JPEG")
    large_image = BytesIO()
    Image.new("RGB", (256, 256), (120, 80, 60)).save(large_image, format="PNG")
    rejected_files = [
        ("images", ("wrong-format.jpg", image.getvalue(), "image/jpeg")),
        ("images", ("truncated.jpg", jpeg.getvalue()[:-2], "image/jpeg")),
        ("images", ("large-dimensions.png", large_image.getvalue(), "image/png")),
        ("images", ("large-file.jpg", b"x" * (1024 * 1024 + 1), "image/jpeg")),
        ("images", ("unsupported.txt", b"text", "text/plain")),
    ]

    response = client.post(
        f"/projects/{project_id}/inspections",
        headers=headers,
        data={"dataset": "dacl10k"},
        files=[
            ("images", ("..\\..\\inspection.png", image.getvalue(), "image/png")),
            *rejected_files,
        ],
    )

    assert response.status_code == 201, response.text
    inspection = response.json()
    assert inspection["photo_count"] == 1
    assert inspection["dataset"] == "dacl10k"
    assert {error["filename"]: error["detail"] for error in inspection["errors"]} == {
        "wrong-format.jpg": "The uploaded file is not a valid image.",
        "truncated.jpg": "The uploaded file is not a valid image.",
        "large-dimensions.png": "Photo dimensions exceed the supported image limit.",
        "large-file.jpg": "Photo exceeds the 1 MB size limit.",
        "unsupported.txt": "Only JPEG, PNG, and WebP photos are accepted.",
    }
    photo = inspection["photos"][0]
    assert photo["filename"] == "inspection.png"
    assert photo["severity"] in {"Minor", "Moderate", "Serious", "Uncertain"}
    assert "model_version" not in photo
    assert "latency_ms" not in photo
    assert "mean_confidence" not in photo
    original = client.get(photo["image_url"], headers=headers)
    assert original.status_code == 200
    assert original.content == image.getvalue()
    assert client.get(photo["thumbnail_url"], headers=headers).status_code == 200
    assert client.get(photo["overlay_url"], headers=headers).status_code == 200

    history = client.get(f"/projects/{project_id}/inspections", headers=headers)
    assert history.status_code == 200
    assert history.json()[0]["photo_count"] == 1
    detail = client.get(
        f"/projects/{project_id}/inspections/{inspection['id']}",
        headers=headers,
    )
    assert detail.status_code == 200
    assert detail.json()["photos"][0]["explanation"]

    user_id = client.get("/auth/me", headers=headers).json()["id"]
    inspection_directory = (
        storage_root / "users" / user_id / project_id / inspection["id"]
    )
    assert inspection_directory.exists()
    other_headers = register(client, "other@example.com")
    assert client.get(
        f"/projects/{project_id}/inspections/{inspection['id']}",
        headers=other_headers,
    ).status_code == 404
    assert client.get(
        photo["image_url"], headers=other_headers
    ).status_code == 404
    assert (
        client.delete(
            f"/projects/{project_id}/inspections/{inspection['id']}",
            headers=headers,
        ).status_code
        == 204
    )
    assert not inspection_directory.exists()
    assert client.get(
        f"/projects/{project_id}/inspections/{inspection['id']}",
        headers=headers,
    ).status_code == 404
    assert len(list(storage_root.rglob("*_thumbnail.jpg"))) == 0

    response = client.post(
        f"/projects/{project_id}/inspections",
        headers=headers,
        data={"dataset": "dacl10k"},
        files=rejected_files,
    )
    assert response.status_code == 400
    assert response.json()["detail"]["message"] == "No valid photos were uploaded."
    assert len(response.json()["detail"]["errors"]) == len(rejected_files)
    assert client.get(f"/projects/{project_id}/inspections", headers=headers).json() == []


@pytest.mark.parametrize(
    ("dataset", "decisions", "score", "highest_priority", "counts", "expected"),
    [
        (
            "facade",
            [(None, 0.0, False)],
            None,
            None,
            (0, 0),
            "Damage scoring is unavailable for this inspection type",
        ),
        (
            "dacl10k",
            [(None, 34.0, True)],
            None,
            None,
            (0, 1),
            "The model scored 0 of 1 photos. 1 photo needs review.",
        ),
        (
            "walls",
            [(97.0, 0.0, False), *[(None, 34.0, True)] * 9],
            None,
            None,
            (1, 9),
            "The model scored 1 of 10 photos. 9 photos need review.",
        ),
        (
            "walls",
            [(40.0, 60.0, False), (None, 0.0, True)],
            None,
            "urgent",
            (1, 1),
            "The highest priority among the scored photos is urgent.",
        ),
        (
            "walls",
            [(97.0, 0.1, False), (97.0, 0.0, False)],
            97.0,
            "monitor",
            (2, 0),
            "The visible-condition estimate is 97.00/100 and the highest priority is monitor.",
        ),
        (
            "dacl10k",
            [(97.0, 0.0, False)],
            None,
            None,
            (0, 1),
            "The model scored 0 of 1 photos. 1 photo needs review.",
        ),
    ],
)
def test_inspection_summary_distinguishes_scoring_and_uncertainty(
    api_client,
    monkeypatch: pytest.MonkeyPatch,
    dataset,
    decisions,
    score,
    highest_priority,
    counts,
    expected,
) -> None:
    client, _ = api_client
    headers = register(client)
    project_id = create_project(client, headers)
    responses = iter(decisions)

    async def predict_photo(image, dataset, **kwargs):
        score, damage_percent, uncertain = next(responses)
        return PredictionResponse(
            filename=image.filename,
            dataset=dataset,
            model_version="test",
            latency_ms=0.0,
            condition_score=score,
            priority=priority(score) if score is not None else None,
            damage_percent=damage_percent,
            explanation="Uncertain: retake a clearer photo." if uncertain else "Prediction ready.",
            uncertain=uncertain,
        )

    monkeypatch.setattr(service, "predict", predict_photo)
    image = BytesIO()
    Image.new("RGB", (32, 24), (120, 80, 60)).save(image, format="PNG")
    response = client.post(
        f"/projects/{project_id}/inspections",
        headers=headers,
        data={"dataset": dataset},
        files=[
            ("images", (f"photo-{index}.png", image.getvalue(), "image/png"))
            for index in range(len(decisions))
        ],
    )
    assert response.status_code == 201, response.text
    inspection = response.json()
    assert inspection["overall_score"] == score
    assert inspection["overall_priority"] == highest_priority
    assert (inspection["scored_photo_count"], inspection["uncertain_photo_count"]) == counts
    assert expected in inspection["summary_text"]
    for photo in inspection["photos"]:
        if photo["uncertain"]:
            assert photo["explanation"] == UNCERTAIN_EXPLANATION
            assert photo["score"] is None
            assert photo["priority"] is None

    # Stored snapshots from earlier versions should not override the photo evidence.
    inspection_id = inspection["id"]
    sessions = app.dependency_overrides[get_db]()
    try:
        db = next(sessions)
        saved = db.get(Inspection, inspection_id)
        saved.overall_score = 97.0
        saved.overall_priority = "monitor"
        saved.summary_text = "Legacy summary"
        db.commit()
    finally:
        sessions.close()

    path = f"/projects/{project_id}/inspections"
    detail = client.get(f"{path}/{inspection_id}", headers=headers)
    assert detail.status_code == 200, detail.text
    restored = detail.json()
    assert restored.pop("photos") == inspection["photos"]
    history = client.get(path, headers=headers)
    assert history.status_code == 200, history.text
    assert history.json() == [restored]
    decision_fields = (
        "overall_score", "overall_priority", "summary_text", "scored_photo_count",
        "uncertain_photo_count",
    )
    for key in decision_fields:
        assert restored[key] == inspection[key]


def test_repeated_image_predictions_have_stable_decision_outputs(
    api_client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _ = api_client
    headers = register(client)
    project_id = create_project(client, headers)
    checkpoint_path = tmp_path / "tiny-deterministic.pt"
    torch.manual_seed(11)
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
    monkeypatch.setattr(service, "_model_cache", {})
    image = BytesIO()
    Image.new("RGB", (32, 24), (100, 110, 120)).save(image, format="PNG")
    file_data = image.getvalue()

    results = []
    for _ in range(2):
        response = client.post(
            f"/projects/{project_id}/inspections",
            headers=headers,
            data={"dataset": "dacl10k"},
            files=[("images", ("same.png", file_data, "image/png"))],
        )
        assert response.status_code == 201
        results.append(response.json()["photos"][0])

    fields = ("damage_percent", "findings", "score", "priority", "severity", "explanation")
    assert {field: results[0][field] for field in fields} == {
        field: results[1][field] for field in fields
    }


def test_customer_friendly_labels_do_not_expose_raw_class_ids() -> None:
    assert friendly_label("Spalling") == "Broken or chipped concrete"
    assert friendly_label("ExposedRebars") == "Visible steel bars"


def test_developer_results_require_admin_or_server_dev_mode(
    api_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _ = api_client
    monkeypatch.setenv("VITE_DEV_MODE", "false")
    assert client.get("/developer/results").status_code == 401
    customer = register(client)
    assert client.get("/developer/results", headers=customer).status_code == 403

    monkeypatch.setattr(auth, "ADMIN_EMAIL", "admin@example.com")
    admin = register(client, "admin@example.com")
    approved = client.get("/developer/results", headers=admin)
    assert approved.status_code == 200
    assert approved.json()["api_status"] == "ok"

    monkeypatch.setenv("VITE_DEV_MODE", "true")
    assert client.get("/developer/results").status_code == 200
