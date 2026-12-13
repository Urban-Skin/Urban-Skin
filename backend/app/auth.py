from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .account_schemas import AuthResponse, LoginRequest, RegisterRequest, UserResponse
from .db.models import User
from .db.session import get_db
from .security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from .settings import ADMIN_EMAIL

router = APIRouter(prefix="/auth", tags=["accounts"])
LOGIN_ATTEMPT_LIMIT = 5
LOGIN_WINDOW_SECONDS = 60
_login_failures: dict[str, deque[float]] = defaultdict(deque)


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _check_login_limit(client_key: str) -> None:
    now = time.monotonic()
    failures = _login_failures[client_key]
    while failures and now - failures[0] >= LOGIN_WINDOW_SECONDS:
        failures.popleft()
    if len(failures) >= LOGIN_ATTEMPT_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed sign-in attempts. Try again in a minute.",
            headers={"Retry-After": str(LOGIN_WINDOW_SECONDS)},
        )


def _record_login_failure(client_key: str) -> None:
    _login_failures[client_key].append(time.monotonic())


def _clear_login_failures(client_key: str) -> None:
    _login_failures.pop(client_key, None)


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthResponse:
    role = "admin" if ADMIN_EMAIL and payload.email == ADMIN_EMAIL else "user"
    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        name=payload.name,
        role=role,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc
    db.refresh(user)
    return AuthResponse(
        access_token=create_access_token(user.id),
        user=UserResponse.model_validate(user),
    )


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthResponse:
    client_key = _client_key(request)
    _check_login_limit(client_key)
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        _record_login_failure(client_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email or password is incorrect.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    _clear_login_failures(client_key)
    return AuthResponse(
        access_token=create_access_token(user.id),
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(user)

