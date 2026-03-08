from pathlib import Path
from uuid import UUID

from config import STORAGE_DIR


def get_project_dir(project_id: UUID) -> Path:
    return STORAGE_DIR / str(project_id)


def get_audio_dir(project_id: UUID) -> Path:
    return get_project_dir(project_id) / "audio"


def get_midi_dir(project_id: UUID) -> Path:
    return get_project_dir(project_id) / "midi"


def get_scores_dir(project_id: UUID) -> Path:
    return get_project_dir(project_id) / "scores"


def get_audio_path(project_id: UUID, section_id: UUID, take_number: int) -> Path:
    return get_audio_dir(project_id) / f"section_{section_id}_take_{take_number}.wav"


def get_midi_path(project_id: UUID, section_id: UUID, take_number: int) -> Path:
    return get_midi_dir(project_id) / f"section_{section_id}_take_{take_number}.mid"


def get_score_path(project_id: UUID, arrangement_id: UUID, ext: str = "pdf") -> Path:
    return get_scores_dir(project_id) / f"arrangement_{arrangement_id}.{ext}"


def ensure_dirs(project_id: UUID) -> None:
    for fn in (get_audio_dir, get_midi_dir, get_scores_dir):
        fn(project_id).mkdir(parents=True, exist_ok=True)
