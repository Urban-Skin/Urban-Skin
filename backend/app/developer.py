"""Serve local experiment evidence to authorized developer sessions."""

import json
import os

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from .db.session import get_db
from .security import bearer_scheme, get_current_user
from .services import inference_service
from .settings import PROJECT_ROOT

router = APIRouter(prefix="/developer", tags=["developer"])


def require_developer(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> None:
    if os.getenv("VITE_DEV_MODE", "false").lower() == "true":
        return
    if get_current_user(credentials, db).role != "admin":
        raise HTTPException(403, "Developer access requires an admin account.")


@router.get("/results", dependencies=[Depends(require_developer)])
def developer_results():
    report_path = PROJECT_ROOT / "reports" / "model_results.json"
    report = {"results": [], "notes": ["Generate model results from the local experiment store."]}
    if report_path.is_file():
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise HTTPException(503, "The local results report could not be read.") from exc
    return {
        "report": report,
        "api_status": "ok",
        "models": [
            {"dataset": dataset, "available": path.is_file(), "format": path.suffix.lstrip(".")}
            for dataset, path in {
                **inference_service.model_paths, "dacl10k": inference_service.model_path
            }.items()
        ],
        "mlflow_url": "http://127.0.0.1:5000/",
    }
