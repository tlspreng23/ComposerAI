import logging
from uuid import UUID

import numpy as np
from fastdtw import fastdtw
from scipy.spatial.distance import cosine as cosine_distance
from sqlalchemy.orm import Session

from config import DTW_WEIGHT, HISTOGRAM_WEIGHT, SIMILARITY_THRESHOLD
from database import Section, Take
from utils.midi_utils import extract_pitch_histogram, midi_to_piano_roll

logger = logging.getLogger(__name__)


def compute_pitch_histogram_similarity(midi1: str, midi2: str) -> float:
    """Cosine similarity between two pitch histograms."""
    h1 = extract_pitch_histogram(midi1)
    h2 = extract_pitch_histogram(midi2)
    if h1.sum() == 0 or h2.sum() == 0:
        return 0.0
    return 1.0 - cosine_distance(h1, h2)


def compute_dtw_similarity(midi1: str, midi2: str, fs: int = 10) -> float:
    """Similarity based on DTW distance of piano rolls."""
    roll1 = midi_to_piano_roll(midi1, fs=fs)
    roll2 = midi_to_piano_roll(midi2, fs=fs)

    if roll1.size == 0 or roll2.size == 0:
        return 0.0

    # Transpose so each row is a time frame
    distance, _ = fastdtw(roll1.T, roll2.T, dist=2)

    # Normalise by average length
    avg_len = (roll1.shape[1] + roll2.shape[1]) / 2
    if avg_len == 0:
        return 0.0

    normalised = distance / (avg_len * 128)  # Scale by max possible per-frame dist
    similarity = max(0.0, 1.0 - normalised)
    return similarity


def compute_similarity(midi1: str, midi2: str) -> float:
    """Weighted combination of histogram and DTW similarity."""
    hist_sim = compute_pitch_histogram_similarity(midi1, midi2)
    dtw_sim = compute_dtw_similarity(midi1, midi2)
    return HISTOGRAM_WEIGHT * hist_sim + DTW_WEIGHT * dtw_sim


def classify_chunk(
    db: Session,
    project_id: UUID,
    midi_path: str,
    threshold: float = SIMILARITY_THRESHOLD,
) -> dict:
    """Classify a new MIDI chunk as a retake of an existing section or a new section.

    Returns a dict with section info and similarity details.
    """
    sections = (
        db.query(Section)
        .filter(Section.project_id == project_id)
        .order_by(Section.order_index)
        .all()
    )

    best_similarity = 0.0
    best_section = None

    for section in sections:
        # Compare against take #1 (the representative take)
        representative = (
            db.query(Take)
            .filter(Take.section_id == section.id, Take.take_number == 1)
            .first()
        )
        if representative is None or representative.midi_path is None:
            continue

        sim = compute_similarity(midi_path, representative.midi_path)
        if sim > best_similarity:
            best_similarity = sim
            best_section = section

    if best_section is not None and best_similarity >= threshold:
        # New take of existing section
        take_count = db.query(Take).filter(Take.section_id == best_section.id).count()
        return {
            "section_id": str(best_section.id),
            "section_name": best_section.name,
            "take_number": take_count + 1,
            "is_new_section": False,
            "similarity": best_similarity,
        }
    else:
        # New section
        section_count = len(sections)
        section_name = f"Section {chr(65 + section_count)}"  # A, B, C, ...
        return {
            "section_id": None,
            "section_name": section_name,
            "take_number": 1,
            "is_new_section": True,
            "similarity": best_similarity if best_section else None,
        }
