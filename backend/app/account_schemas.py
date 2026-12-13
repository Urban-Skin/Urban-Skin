from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ProjectType = Literal["house", "shop", "market", "building", "bridge", "road", "other"]
Criticality = Literal["low", "normal", "high"]
Role = Literal["user", "admin"]


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=100)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("Enter a valid email address.")
        return normalized

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Name cannot be blank.")
        return normalized


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("Enter a valid email address.")
        return normalized


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    name: str
    role: Role
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserResponse


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    type: ProjectType
    address: str | None = Field(default=None, max_length=300)
    notes: str | None = Field(default=None, max_length=5000)
    criticality: Criticality = "normal"

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Project name cannot be blank.")
        return normalized


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    type: ProjectType | None = None
    address: str | None = Field(default=None, max_length=300)
    notes: str | None = Field(default=None, max_length=5000)
    criticality: Criticality | None = None

    @field_validator("name")
    @classmethod
    def validate_optional_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Project name cannot be blank.")
        return normalized


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    type: ProjectType
    address: str | None
    notes: str | None
    criticality: Criticality
    created_at: datetime


class PhotoFinding(BaseModel):
    label: str
    percent: float


class InspectionPhotoResponse(BaseModel):
    id: str
    filename: str
    score: float | None
    priority: str | None
    severity: str
    damage_percent: float
    findings: list[PhotoFinding]
    explanation: str
    uncertain: bool
    image_url: str
    thumbnail_url: str
    overlay_url: str | None


class InspectionSummaryResponse(BaseModel):
    id: str
    project_id: str
    dataset: str
    created_at: datetime
    overall_score: float | None
    overall_damage_percent: float
    overall_priority: str | None
    summary_text: str
    photo_count: int
    scored_photo_count: int
    uncertain_photo_count: int


class InspectionDetailResponse(InspectionSummaryResponse):
    photos: list[InspectionPhotoResponse]


class FileIssue(BaseModel):
    filename: str
    detail: str


class InspectionCreateResponse(InspectionDetailResponse):
    errors: list[FileIssue] = Field(default_factory=list)

