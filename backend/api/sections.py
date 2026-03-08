from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import Section, Take, get_db
from schemas import SectionCreate, SectionOut, SectionUpdate


class ReorderItem(BaseModel):
    section_id: UUID
    order_index: int

router = APIRouter()


def _section_to_out(section: Section, db: Session) -> dict:
    take_count = db.query(Take).filter(Take.section_id == section.id).count()
    return SectionOut(
        id=section.id,
        project_id=section.project_id,
        order_index=section.order_index,
        name=section.name,
        auto_detected=section.auto_detected,
        created_at=section.created_at,
        take_count=take_count,
    )


@router.post("/{project_id}", response_model=SectionOut)
def create_section(project_id: UUID, data: SectionCreate, db: Session = Depends(get_db)):
    if data.order_index is None:
        max_idx = (
            db.query(Section.order_index)
            .filter(Section.project_id == project_id)
            .order_by(Section.order_index.desc())
            .first()
        )
        order_index = (max_idx[0] + 1) if max_idx else 0
    else:
        order_index = data.order_index

    section = Section(
        project_id=project_id,
        name=data.name,
        order_index=order_index,
        auto_detected=False,
    )
    db.add(section)
    db.commit()
    db.refresh(section)
    return _section_to_out(section, db)


@router.get("/{project_id}", response_model=list[SectionOut])
def list_sections(project_id: UUID, db: Session = Depends(get_db)):
    sections = (
        db.query(Section)
        .filter(Section.project_id == project_id)
        .order_by(Section.order_index)
        .all()
    )
    return [_section_to_out(s, db) for s in sections]


@router.put("/{section_id}", response_model=SectionOut)
def update_section(section_id: UUID, data: SectionUpdate, db: Session = Depends(get_db)):
    section = db.query(Section).filter(Section.id == section_id).first()
    if not section:
        raise HTTPException(404, "Section not found")
    if data.name is not None:
        section.name = data.name
    if data.order_index is not None:
        section.order_index = data.order_index
    db.commit()
    db.refresh(section)
    return _section_to_out(section, db)


@router.put("/{project_id}/reorder")
def reorder_sections(
    project_id: UUID,
    items: List[ReorderItem],
    db: Session = Depends(get_db),
):
    """Reorder sections by updating their order_index values."""
    for item in items:
        section = db.query(Section).filter(
            Section.id == item.section_id,
            Section.project_id == project_id,
        ).first()
        if section:
            section.order_index = item.order_index
    db.commit()
    return {"ok": True}


@router.delete("/{section_id}")
def delete_section(section_id: UUID, db: Session = Depends(get_db)):
    section = db.query(Section).filter(Section.id == section_id).first()
    if not section:
        raise HTTPException(404, "Section not found")
    db.delete(section)
    db.commit()
    return {"ok": True}
