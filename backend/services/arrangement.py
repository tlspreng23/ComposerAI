import logging
from uuid import UUID

from sqlalchemy.orm import Session

from database import Arrangement, Section, Take
from utils.midi_utils import concatenate_midi_files
from utils.storage import ensure_dirs, get_midi_path

logger = logging.getLogger(__name__)


def auto_select_best_takes(db: Session, project_id: UUID) -> dict[str, str]:
    """Select the highest quality take for each section.

    Returns dict mapping section_id -> take_id.
    """
    sections = (
        db.query(Section)
        .filter(Section.project_id == project_id)
        .order_by(Section.order_index)
        .all()
    )

    selections = {}
    for section in sections:
        best_take = (
            db.query(Take)
            .filter(Take.section_id == section.id)
            .order_by(Take.quality_score.desc().nullslast())
            .first()
        )
        if best_take:
            selections[str(section.id)] = str(best_take.id)
            # Mark as selected
            db.query(Take).filter(Take.section_id == section.id).update(
                {"is_selected": False}
            )
            best_take.is_selected = True

    db.commit()
    return selections


def analyze_key_compatibility(midi_paths: list[str]) -> list[dict]:
    """Analyze key of each MIDI file and flag abrupt key changes."""
    try:
        import music21
    except ImportError:
        logger.warning("music21 not available, skipping key analysis")
        return []

    results = []
    prev_key = None

    for path in midi_paths:
        score = music21.converter.parse(path)
        key = score.analyze("key")
        result = {
            "path": path,
            "key": str(key),
            "key_confidence": key.correlationCoefficient,
        }
        if prev_key is not None:
            result["key_change_from"] = str(prev_key)
            # Flag if not closely related
            if prev_key.tonic.name != key.tonic.name:
                result["abrupt_key_change"] = True
        results.append(result)
        prev_key = key

    return results


def create_arrangement_midi(
    db: Session,
    project_id: UUID,
    section_order: list[dict] | None = None,
    take_selections: dict[str, str] | None = None,
) -> str:
    """Create a concatenated MIDI file for the arrangement.

    Args:
        section_order: List of {"section_id": str} dicts in desired order.
                       If None, uses database order.
        take_selections: Map of section_id -> take_id.
                         If None, uses auto-selected best takes.

    Returns:
        Path to the combined MIDI file.
    """
    ensure_dirs(project_id)

    if take_selections is None:
        take_selections = auto_select_best_takes(db, project_id)

    if section_order is None:
        sections = (
            db.query(Section)
            .filter(Section.project_id == project_id)
            .order_by(Section.order_index)
            .all()
        )
        section_ids = [str(s.id) for s in sections]
    else:
        section_ids = [item["section_id"] for item in section_order]

    midi_paths = []
    for section_id in section_ids:
        take_id = take_selections.get(section_id)
        if take_id:
            take = db.query(Take).filter(Take.id == take_id).first()
            if take and take.midi_path:
                midi_paths.append(take.midi_path)

    if not midi_paths:
        raise ValueError("No MIDI files available for arrangement")

    from utils.storage import get_scores_dir

    output_path = get_scores_dir(project_id) / "arrangement_combined.mid"
    concatenate_midi_files(midi_paths, str(output_path))
    return str(output_path)
