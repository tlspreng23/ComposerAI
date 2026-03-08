from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from database import Take, get_db
from schemas import TakeOut

router = APIRouter()


@router.get("/section/{section_id}", response_model=list[TakeOut])
def list_takes(section_id: UUID, db: Session = Depends(get_db)):
    return (
        db.query(Take)
        .filter(Take.section_id == section_id)
        .order_by(Take.take_number)
        .all()
    )


@router.put("/{take_id}/select")
def select_take(take_id: UUID, db: Session = Depends(get_db)):
    take = db.query(Take).filter(Take.id == take_id).first()
    if not take:
        raise HTTPException(404, "Take not found")

    # Deselect all takes in the same section
    db.query(Take).filter(Take.section_id == take.section_id).update(
        {"is_selected": False}
    )
    take.is_selected = True
    db.commit()
    return {"ok": True}


@router.get("/{take_id}/audio")
def get_take_audio(take_id: UUID, db: Session = Depends(get_db)):
    take = db.query(Take).filter(Take.id == take_id).first()
    if not take or not take.audio_path:
        raise HTTPException(404, "Audio not found")

    path = Path(take.audio_path)
    if not path.exists():
        raise HTTPException(404, "Audio file not found on disk")

    return FileResponse(str(path), media_type="audio/wav")


@router.get("/{take_id}/midi")
def get_take_midi(take_id: UUID, db: Session = Depends(get_db)):
    take = db.query(Take).filter(Take.id == take_id).first()
    if not take or not take.midi_path:
        raise HTTPException(404, "MIDI not found")

    path = Path(take.midi_path)
    if not path.exists():
        raise HTTPException(404, "MIDI file not found on disk")

    return FileResponse(str(path), media_type="audio/midi")


@router.delete("/{take_id}")
def delete_take(take_id: UUID, db: Session = Depends(get_db)):
    take = db.query(Take).filter(Take.id == take_id).first()
    if not take:
        raise HTTPException(404, "Take not found")
    db.delete(take)
    db.commit()
    return {"ok": True}
