from typing import Any
from datetime import datetime
from pydantic import BaseModel, Field
from app.schema.visibility import GenerationStatus, VisibilityStatus

class GenerationRequest(BaseModel):
    text: str = Field(..., min_length=1)
    voice_id: str | None = None
    provider: str
    language: str = "en"
    metadata: dict[str, Any] = Field(default_factory=dict)

class GenerationResponse(BaseModel):
    generation_id: str
    generation_status: str
    message: str
    audio_url: str | None = None


class GenerationHistoryItem(BaseModel):
    id: str
    voice_id: str | None
    voice_name: str
    text: str
    audio_url: str | None
    temperature: float
    top_p: float
    top_k: int
    repetition_penalty: float
    status: VisibilityStatus
    provider: str
    created_at: datetime
    generation_status: GenerationStatus
    last_activity: datetime


class GenerationSearchItem(BaseModel):
    id: str
    text: str
    created_at: datetime
    provider: str
    text: str


class GenerationHistoryResponse(BaseModel):
    items: list[GenerationHistoryItem]


class GenerationStatus(BaseModel):
    generation_status: str
    audio_url: str | None
