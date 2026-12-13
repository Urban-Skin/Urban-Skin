"""Pydantic contracts exposed by the inference API."""

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    model_version: str
    device: str
    gpu_available: bool = False


class ModelMetadata(BaseModel):
    name: str
    architecture: str
    task: str
    model_loaded: bool
    model_version: str
    classes: list[str] = Field(default_factory=list)
    metrics: dict[str, float] = Field(default_factory=dict)
    runtime: str = "PyTorch"


class PredictionResponse(BaseModel):
    filename: str
    dataset: str = "dacl10k"
    model_version: str
    latency_ms: float
    detections: list[dict[str, object]] = Field(default_factory=list)
    class_percentages: dict[str, float] = Field(default_factory=dict)
    damage_class_percentages: dict[str, float] = Field(default_factory=dict)
    damage_percent: float = 0.0
    affected_area_percent: float = 0.0
    mean_confidence: float = 0.0
    condition_score: float | None = None
    priority: str | None = None
    severity: str = "Uncertain"
    explanation: str = ""
    uncertain: bool = False
    overlay_data_url: str | None = None


class FileError(BaseModel):
    filename: str
    detail: str


class BatchPredictionResponse(BaseModel):
    dataset: str
    area_name: str
    image_count: int
    average_affected_area_percent: float
    average_condition_score: float | None = None
    priority_counts: dict[str, int] = Field(default_factory=dict)
    average_class_percentages: dict[str, float] = Field(default_factory=dict)
    ranked_photos: list[PredictionResponse] = Field(default_factory=list)
    errors: list[FileError] = Field(default_factory=list)
