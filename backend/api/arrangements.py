from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from database import Arrangement, Section, get_db
from schemas import ArrangementCreate, ArrangementOut
from services.arrangement import auto_select_best_takes, analyze_key_compatibility
from services.engraving import engrave_score
from utils.midi_utils import get_note_sequence

router = APIRouter()


@router.post("/{project_id}", response_model=ArrangementOut)
def create_arrangement(
    project_id: UUID,
    data: ArrangementCreate,
    db: Session = Depends(get_db),
):
    # Build section order from DB if not provided
    if data.section_order is None:
        sections = (
            db.query(Section)
            .filter(Section.project_id == project_id)
            .order_by(Section.order_index)
            .all()
        )
        section_order = [{"section_id": str(s.id)} for s in sections]
    else:
        section_order = data.section_order

    # Auto-select best takes if not specified
    if data.take_selections is None:
        auto_select_best_takes(db, project_id)

    # Mark previous arrangements as not current
    db.query(Arrangement).filter(
        Arrangement.project_id == project_id
    ).update({"is_current": False})

    arrangement = Arrangement(
        project_id=project_id,
        name=data.name,
        section_order=section_order,
        is_current=True,
    )
    db.add(arrangement)
    db.commit()
    db.refresh(arrangement)
    return arrangement


@router.post("/{arrangement_id}/generate-score")
def generate_score(
    arrangement_id: UUID,
    instrument: str = "piano",
    grid: str = "16th",
    db: Session = Depends(get_db),
):
    try:
        result = engrave_score(db, arrangement_id, instrument=instrument, grid=grid)
        return result
    except Exception as e:
        raise HTTPException(500, str(e))


@router.post("/{project_id}/auto-arrange")
def auto_arrange(
    project_id: UUID,
    instrument: str = "piano",
    grid: str = "16th",
    db: Session = Depends(get_db),
):
    """Auto-select best takes, create arrangement, and generate score in one step."""
    # Auto-select best takes
    selections = auto_select_best_takes(db, project_id)

    # Build section order from DB
    sections = (
        db.query(Section)
        .filter(Section.project_id == project_id)
        .order_by(Section.order_index)
        .all()
    )
    if not sections:
        raise HTTPException(400, "No sections found for this project")

    section_order = [{"section_id": str(s.id)} for s in sections]

    # Mark previous arrangements as not current
    db.query(Arrangement).filter(
        Arrangement.project_id == project_id
    ).update({"is_current": False})

    arrangement = Arrangement(
        project_id=project_id,
        name="Auto Arrangement",
        section_order=section_order,
        is_current=True,
    )
    db.add(arrangement)
    db.commit()
    db.refresh(arrangement)

    # Generate score
    try:
        score_result = engrave_score(db, arrangement.id, instrument=instrument, grid=grid)
    except Exception as e:
        score_result = {"error": str(e)}

    # Refresh to pick up score_pdf_path set by engrave_score
    db.refresh(arrangement)

    return {
        "arrangement": ArrangementOut.model_validate(arrangement).model_dump(),
        "score": score_result,
        "take_selections": selections,
    }


@router.get("/{project_id}", response_model=list[ArrangementOut])
def list_arrangements(project_id: UUID, db: Session = Depends(get_db)):
    return (
        db.query(Arrangement)
        .filter(Arrangement.project_id == project_id)
        .order_by(Arrangement.created_at.desc())
        .all()
    )


@router.get("/{arrangement_id}/pdf")
def get_pdf(arrangement_id: UUID, db: Session = Depends(get_db)):
    arrangement = db.query(Arrangement).filter(Arrangement.id == arrangement_id).first()
    if not arrangement or not arrangement.score_pdf_path:
        raise HTTPException(404, "PDF not found")

    path = Path(arrangement.score_pdf_path)
    if not path.exists():
        raise HTTPException(404, "PDF file not found on disk")

    return FileResponse(str(path), media_type="application/pdf")


@router.get("/{arrangement_id}/musicxml")
def get_musicxml(arrangement_id: UUID, db: Session = Depends(get_db)):
    arrangement = db.query(Arrangement).filter(Arrangement.id == arrangement_id).first()
    if not arrangement or not arrangement.score_musicxml_path:
        raise HTTPException(404, "MusicXML not found")

    path = Path(arrangement.score_musicxml_path)
    if not path.exists():
        raise HTTPException(404, "MusicXML file not found on disk")

    return FileResponse(str(path), media_type="application/xml")


@router.get("/{arrangement_id}/notes")
def get_notes(arrangement_id: UUID, db: Session = Depends(get_db)):
    """Return the note list from the arrangement's combined MIDI."""
    arrangement = db.query(Arrangement).filter(Arrangement.id == arrangement_id).first()
    if not arrangement:
        raise HTTPException(404, "Arrangement not found")

    # Find the combined MIDI
    from utils.storage import get_scores_dir
    midi_path = get_scores_dir(arrangement.project_id) / "arrangement_combined.mid"
    if not midi_path.exists():
        raise HTTPException(404, "Combined MIDI not found — generate score first")

    notes = get_note_sequence(str(midi_path))
    return {"notes": notes}


@router.put("/{arrangement_id}/notes")
def update_notes(
    arrangement_id: UUID,
    notes: list[dict],
    db: Session = Depends(get_db),
):
    """Accept edited notes, rebuild MIDI, and regenerate score."""
    import pretty_midi

    arrangement = db.query(Arrangement).filter(Arrangement.id == arrangement_id).first()
    if not arrangement:
        raise HTTPException(404, "Arrangement not found")

    from utils.storage import get_scores_dir
    midi_path = get_scores_dir(arrangement.project_id) / "arrangement_combined.mid"

    # Build new MIDI from note list
    pm = pretty_midi.PrettyMIDI()
    piano = pretty_midi.Instrument(program=0, name="Piano")
    for n in notes:
        piano.notes.append(pretty_midi.Note(
            velocity=int(n.get("velocity", 80)),
            pitch=int(n["pitch"]),
            start=float(n["start"]),
            end=float(n["end"]),
        ))
    pm.instruments.append(piano)
    pm.write(str(midi_path))

    # Regenerate score
    try:
        result = engrave_score(db, arrangement_id)
        return {"ok": True, "score": result}
    except Exception as e:
        raise HTTPException(500, f"Score regeneration failed: {e}")
