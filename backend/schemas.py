from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


# --- Project ---

class ProjectCreate(BaseModel):
    name: str
    instrument: str = "piano"
    tempo_bpm: int = 120
    key_signature: str = "C major"
    time_signature: str = "4/4"


class ProjectOut(BaseModel):
    id: UUID
    name: str
    instrument: str
    tempo_bpm: int
    key_signature: str
    time_signature: str
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Section ---

class SectionCreate(BaseModel):
    name: str
    order_index: Optional[int] = None


class SectionUpdate(BaseModel):
    name: Optional[str] = None
    order_index: Optional[int] = None


class SectionOut(BaseModel):
    id: UUID
    project_id: UUID
    order_index: int
    name: str
    auto_detected: bool
    created_at: datetime
    take_count: int = 0

    model_config = {"from_attributes": True}


# --- Take ---

class TakeOut(BaseModel):
    id: UUID
    section_id: UUID
    take_number: int
    audio_path: Optional[str]
    midi_path: Optional[str]
    duration_seconds: Optional[float]
    quality_score: Optional[float]
    is_selected: bool
    similarity_score: Optional[float]
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Arrangement ---

class ArrangementCreate(BaseModel):
    name: str = "Arrangement 1"
    section_order: Optional[list[dict]] = None
    take_selections: Optional[dict[str, str]] = None  # section_id -> take_id


class ArrangementOut(BaseModel):
    id: UUID
    project_id: UUID
    name: str
    section_order: list
    score_pdf_path: Optional[str]
    score_musicxml_path: Optional[str]
    is_current: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# --- WebSocket messages ---

class ChunkResult(BaseModel):
    section_id: str
    section_name: str
    take_number: int
    is_new_section: bool
    similarity_score: Optional[float]
    quality_score: Optional[float]
    duration_seconds: float


class QualityDetail(BaseModel):
    rhythm_consistency: float
    note_completeness: float
    dynamics_variance: float
    tempo_stability: float
    overall_score: float
