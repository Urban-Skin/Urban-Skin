from __future__ import annotations

import base64
import logging
import re
import shutil
import uuid
from io import BytesIO
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from PIL import Image, ImageOps
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from urban_skin.decision.health import (
    MIN_VISIBLE_DAMAGE_PERCENT,
    UNCERTAIN_EXPLANATION,
    has_required_damage_evidence,
)
from urban_skin.decision.labels import friendly_label

from .account_schemas import (
    FileIssue,
    InspectionCreateResponse,
    InspectionDetailResponse,
    InspectionPhotoResponse,
    InspectionSummaryResponse,
    PhotoFinding,
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
)
from .db.models import Inspection, Photo, Project, User
from .db.session import get_db
from .inference import DATASETS
from .security import get_current_user
from .services import inference_service as service
from .settings import MAX_IMAGE_PIXELS, MAX_UPLOAD_BYTES, STORAGE_ROOT

router = APIRouter(prefix="/projects", tags=["projects"])
logger = logging.getLogger(__name__)
MAX_INSPECTION_PHOTOS = 40
CRITICALITY_FACTORS = {"low": 0.75, "normal": 1.0, "high": 1.5}
PRIORITY_ORDER = {"urgent": 0, "planned": 1, "monitor": 2, None: 3}
IMAGE_FORMATS = {
    "image/jpeg": ("JPEG", ".jpg"),
    "image/png": ("PNG", ".png"),
    "image/webp": ("WEBP", ".webp"),
}


def _owned_project(db: Session, user: User, project_id: str) -> Project:
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == user.id)
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


def _inspection_directory(user_id: str, project_id: str, inspection_id: str) -> Path:
    root = STORAGE_ROOT.resolve()
    directory = (root / "users" / user_id / project_id / inspection_id).resolve()
    if not directory.is_relative_to(root):
        raise RuntimeError("Generated storage path escaped the configured storage root.")
    return directory


def _checked_storage_directory(directory: Path) -> Path:
    root = STORAGE_ROOT.resolve()
    target = directory.resolve()
    if target == root or not target.is_relative_to(root):
        raise RuntimeError("Refusing to remove a path outside the configured storage root.")
    return target


def _remove_directory(directory: Path) -> None:
    target = _checked_storage_directory(directory)
    if target.exists():
        shutil.rmtree(target)


def _delete_record_and_files(db: Session, record: Project | Inspection, directory: Path) -> None:
    target = _checked_storage_directory(directory)
    pending = target.with_name(f".pending-delete-{target.name}")
    staged = None
    try:
        db.delete(record)
        db.flush()
        if pending.exists():
            raise FileExistsError(f"An earlier deletion still has staged files at {pending}")
        if target.exists():
            staged = target.rename(pending)
        db.commit()
    except Exception:
        try:
            if staged is not None:
                staged.rename(target)
        finally:
            db.rollback()
        raise

    if staged is not None:
        try:
            _remove_directory(staged)
        except OSError:
            logger.exception("Could not remove staged inspection media at %s", staged)


def _stored_path(path: Path) -> str:
    return path.resolve().relative_to(STORAGE_ROOT.resolve()).as_posix()


def _safe_filename(filename: str | None) -> str:
    basename = (filename or "photo").replace("\\", "/").rsplit("/", maxsplit=1)[-1]
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", basename).strip()
    return cleaned[:255] or "photo"


def _photo_is_uncertain(dataset: str, photo: Photo) -> bool:
    return photo.uncertain or not has_required_damage_evidence(dataset, photo.damage_percent)


def _photo_response(inspection: Inspection, photo: Photo) -> InspectionPhotoResponse:
    uncertain = _photo_is_uncertain(inspection.dataset, photo)
    findings = [
        PhotoFinding(label=item["label"], percent=float(item["percent"]))
        for item in photo.findings
    ]
    base_url = f"/projects/{inspection.project_id}/inspections/{inspection.id}/photos/{photo.id}"
    return InspectionPhotoResponse(
        id=photo.id,
        filename=photo.filename,
        score=None if uncertain else photo.score,
        priority=None if uncertain else photo.priority,
        severity="Uncertain" if uncertain else photo.severity,
        damage_percent=photo.damage_percent,
        findings=findings,
        explanation=UNCERTAIN_EXPLANATION if uncertain else photo.explanation,
        uncertain=uncertain,
        image_url=f"{base_url}/original",
        thumbnail_url=f"{base_url}/thumbnail",
        overlay_url=f"{base_url}/overlay" if photo.overlay_path else None,
    )


def _inspection_summary(inspection: Inspection) -> InspectionSummaryResponse:
    photos = inspection.photos
    scored_photos = []
    uncertain_photo_count = 0
    for photo in photos:
        if _photo_is_uncertain(inspection.dataset, photo):
            uncertain_photo_count += 1
        elif photo.score is not None:
            scored_photos.append(photo)
    scored_photo_count = len(scored_photos)
    overall_score = (
        round(sum(photo.score for photo in scored_photos) / scored_photo_count, 2)
        if scored_photo_count and scored_photo_count == len(photos)
        else None
    )
    overall_priority = min(
        (photo.priority for photo in scored_photos),
        key=lambda item: PRIORITY_ORDER[item],
        default=None,
    )
    if overall_score is None and overall_priority == "monitor":
        overall_priority = None
    return InspectionSummaryResponse(
        id=inspection.id,
        project_id=inspection.project_id,
        dataset=inspection.dataset,
        created_at=inspection.created_at,
        overall_score=overall_score,
        overall_damage_percent=inspection.overall_damage_percent,
        overall_priority=overall_priority,
        summary_text=_inspection_summary_text(
            overall_score, overall_priority, photos, scored_photo_count, uncertain_photo_count
        ),
        photo_count=len(photos),
        scored_photo_count=scored_photo_count,
        uncertain_photo_count=uncertain_photo_count,
    )


def _inspection_detail(inspection: Inspection) -> InspectionDetailResponse:
    summary = _inspection_summary(inspection)
    return InspectionDetailResponse(
        **summary.model_dump(),
        photos=[_photo_response(inspection, photo) for photo in inspection.photos],
    )


def _media_path(relative_path: str | None) -> Path:
    if not relative_path:
        raise HTTPException(status_code=404, detail="Photo variant not found.")
    root = STORAGE_ROOT.resolve()
    target = (root / Path(*relative_path.split("/"))).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise HTTPException(status_code=404, detail="Photo file not found.")
    return target


def _inspection_summary_text(
    overall_score: float | None,
    overall_priority: str | None,
    photos: list[Photo],
    scored_photo_count: int,
    uncertain_photo_count: int,
) -> str:
    photo_count = len(photos)
    reviewed = f"Reviewed {photo_count} {'photo' if photo_count == 1 else 'photos'}."
    if overall_score is None:
        if uncertain_photo_count:
            noun = "photo needs" if uncertain_photo_count == 1 else "photos need"
            result = (
                f"The model scored {scored_photo_count} of {photo_count} photos. "
                f"{uncertain_photo_count} {noun} review."
            )
            if overall_priority:
                result += f" The highest priority among the scored photos is {overall_priority}."
            return result
        return (
            f"{reviewed} Damage scoring is unavailable for this inspection type. "
            "A qualified inspector can assess the area."
        )
    has_visible_damage = any(
        photo.damage_percent >= MIN_VISIBLE_DAMAGE_PERCENT for photo in photos
    )
    if has_visible_damage:
        finding = (
            f"The visible-condition estimate is {overall_score:.2f}/100 and the "
            f"highest priority is {overall_priority}."
        )
    else:
        finding = "No visible damage detected in the scored photos."
    return (
        f"{reviewed} {finding} "
        "This is based on visible damage only, not a structural guarantee."
    )


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectResponse:
    project = Project(owner_id=user.id, **payload.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return ProjectResponse.model_validate(project)


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ProjectResponse]:
    projects = db.scalars(
        select(Project)
        .where(Project.owner_id == user.id)
        .order_by(Project.created_at.desc())
    ).all()
    return [ProjectResponse.model_validate(project) for project in projects]


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectResponse:
    return ProjectResponse.model_validate(_owned_project(db, user, project_id))


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectResponse:
    project = _owned_project(db, user, project_id)
    updates = payload.model_dump(exclude_unset=True)
    for field in ("name", "type", "criticality"):
        if field in updates and updates[field] is None:
            raise HTTPException(status_code=422, detail=f"{field} cannot be null.")
    for field, value in updates.items():
        setattr(project, field, value)
    db.commit()
    db.refresh(project)
    return ProjectResponse.model_validate(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    project = _owned_project(db, user, project_id)
    directory = STORAGE_ROOT / "users" / user.id / project.id
    _delete_record_and_files(db, project, directory)


@router.post(
    "/{project_id}/inspections",
    response_model=InspectionCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_inspection(
    project_id: str,
    images: list[UploadFile] = File(...),
    dataset: str = Form("dacl10k"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> InspectionCreateResponse:
    project = _owned_project(db, user, project_id)
    if dataset not in DATASETS:
        raise HTTPException(status_code=422, detail="Choose a supported inspection model.")
    if not images or len(images) > MAX_INSPECTION_PHOTOS:
        raise HTTPException(
            status_code=422,
            detail=f"Upload between 1 and {MAX_INSPECTION_PHOTOS} photos.",
        )

    inspection_id = str(uuid.uuid4())
    directory = _inspection_directory(user.id, project.id, inspection_id)
    inspection = Inspection(
        id=inspection_id,
        project_id=project.id,
        dataset=dataset,
        summary_text="Inspection results are being prepared.",
    )
    errors: list[FileIssue] = []
    saved_photos: list[Photo] = []
    created = False

    try:
        for upload in images:
            filename = _safe_filename(upload.filename)
            image_type = IMAGE_FORMATS.get(upload.content_type or "")
            if image_type is None:
                errors.append(
                    FileIssue(
                        filename=filename,
                        detail="Only JPEG, PNG, and WebP photos are accepted.",
                    )
                )
                continue
            image_format, suffix = image_type
            contents = await upload.read(MAX_UPLOAD_BYTES + 1)
            if len(contents) > MAX_UPLOAD_BYTES:
                errors.append(
                    FileIssue(
                        filename=filename,
                        detail=(
                            f"Photo exceeds the {MAX_UPLOAD_BYTES // (1024 * 1024)} MB "
                            "size limit."
                        ),
                    )
                )
                continue
            try:
                with Image.open(BytesIO(contents), formats=[image_format]) as decoded:
                    if decoded.width * decoded.height > MAX_IMAGE_PIXELS:
                        errors.append(
                            FileIssue(
                                filename=filename,
                                detail="Photo dimensions exceed the supported image limit.",
                            )
                        )
                        continue
                    thumbnail = ImageOps.exif_transpose(decoded).convert("RGB")
                    thumbnail.thumbnail((320, 320), Image.Resampling.LANCZOS)
            except (OSError, Image.DecompressionBombError):
                errors.append(
                    FileIssue(filename=filename, detail="The uploaded file is not a valid image.")
                )
                continue
            await upload.seek(0)
            try:
                prediction = await service.predict(
                    upload,
                    dataset,
                    include_overlay=True,
                    criticality=CRITICALITY_FACTORS[project.criticality],
                )
            except HTTPException as exc:
                if exc.status_code != 400:
                    raise
                errors.append(FileIssue(filename=filename, detail=str(exc.detail)))
                continue

            directory.mkdir(parents=True, exist_ok=True)
            photo_id = str(uuid.uuid4())
            original_path = directory / f"{photo_id}{suffix}"
            thumbnail_path = directory / f"{photo_id}_thumbnail.jpg"
            original_path.write_bytes(contents)
            thumbnail.save(thumbnail_path, format="JPEG", quality=84, optimize=True)

            overlay_path: Path | None = None
            if prediction.overlay_data_url:
                prefix = "data:image/jpeg;base64,"
                if prediction.overlay_data_url.startswith(prefix):
                    overlay_bytes = base64.b64decode(
                        prediction.overlay_data_url[len(prefix) :], validate=True
                    )
                    overlay_path = directory / f"{photo_id}_overlay.jpg"
                    overlay_path.write_bytes(overlay_bytes)

            findings = [
                {"label": friendly_label(name), "percent": value}
                for name, value in prediction.damage_class_percentages.items()
                if value >= MIN_VISIBLE_DAMAGE_PERCENT
            ]
            photo = Photo(
                id=photo_id,
                inspection_id=inspection_id,
                filename=filename,
                stored_path=_stored_path(original_path),
                thumbnail_path=_stored_path(thumbnail_path),
                score=prediction.condition_score,
                priority=prediction.priority,
                severity=prediction.severity,
                uncertain=prediction.uncertain,
                damage_percent=prediction.damage_percent,
                findings=findings,
                explanation=prediction.explanation,
                overlay_path=_stored_path(overlay_path) if overlay_path else None,
            )
            saved_photos.append(photo)

        if not saved_photos:
            raise HTTPException(
                status_code=400,
                detail={
                    "message": "No valid photos were uploaded.",
                    "errors": [item.model_dump() for item in errors],
                },
            )

        inspection.photos.extend(saved_photos)
        inspection.overall_damage_percent = round(
            sum(photo.damage_percent for photo in saved_photos) / len(saved_photos), 4
        )
        db.add(inspection)
        db.flush()
        summary = _inspection_summary(inspection)
        inspection.overall_score = summary.overall_score
        inspection.overall_priority = summary.overall_priority
        inspection.summary_text = summary.summary_text
        db.commit()
        created = True
    except (HTTPException, SQLAlchemyError, OSError):
        db.rollback()
        raise
    finally:
        if not created and directory.exists():
            _remove_directory(directory)

    saved_inspection = db.scalar(
        select(Inspection)
        .options(selectinload(Inspection.photos))
        .where(Inspection.id == inspection_id, Inspection.project_id == project.id)
    )
    if saved_inspection is None:
        raise HTTPException(status_code=500, detail="Inspection was saved but could not be read.")
    detail = _inspection_detail(saved_inspection)
    return InspectionCreateResponse(
        **detail.model_dump(),
        errors=errors,
    )


@router.get("/{project_id}/inspections", response_model=list[InspectionSummaryResponse])
def list_inspections(
    project_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[InspectionSummaryResponse]:
    project = _owned_project(db, user, project_id)
    inspections = db.scalars(
        select(Inspection)
        .options(selectinload(Inspection.photos))
        .where(Inspection.project_id == project.id)
        .order_by(Inspection.created_at.desc())
    ).all()
    return [_inspection_summary(item) for item in inspections]


@router.get(
    "/{project_id}/inspections/{inspection_id}",
    response_model=InspectionDetailResponse,
)
def get_inspection(
    project_id: str,
    inspection_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> InspectionDetailResponse:
    project = _owned_project(db, user, project_id)
    inspection = db.scalar(
        select(Inspection)
        .options(selectinload(Inspection.photos))
        .where(Inspection.id == inspection_id, Inspection.project_id == project.id)
    )
    if inspection is None:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    return _inspection_detail(inspection)


@router.delete(
    "/{project_id}/inspections/{inspection_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_inspection(
    project_id: str,
    inspection_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    project = _owned_project(db, user, project_id)
    inspection = db.scalar(
        select(Inspection).where(
            Inspection.id == inspection_id, Inspection.project_id == project.id
        )
    )
    if inspection is None:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    directory = _inspection_directory(user.id, project.id, inspection.id)
    _delete_record_and_files(db, inspection, directory)


@router.get(
    "/{project_id}/inspections/{inspection_id}/photos/{photo_id}/{variant}",
    response_class=FileResponse,
)
def get_inspection_photo(
    project_id: str,
    inspection_id: str,
    photo_id: str,
    variant: Literal["original", "thumbnail", "overlay"],
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FileResponse:
    project = _owned_project(db, user, project_id)
    photo = db.scalar(
        select(Photo)
        .join(Inspection, Photo.inspection_id == Inspection.id)
        .where(
            Photo.id == photo_id,
            Inspection.id == inspection_id,
            Inspection.project_id == project.id,
        )
    )
    if photo is None:
        raise HTTPException(status_code=404, detail="Photo not found.")
    relative_path = {
        "original": photo.stored_path,
        "thumbnail": photo.thumbnail_path,
        "overlay": photo.overlay_path,
    }[variant]
    path = _media_path(relative_path)
    media_type = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }.get(path.suffix.lower(), "application/octet-stream")
    return FileResponse(path, media_type=media_type)
