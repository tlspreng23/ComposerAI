import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    TypeDecorator,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, relationship, sessionmaker

from config import DATABASE_URL


# --- SQLite-compatible custom types ---

class GUID(TypeDecorator):
    """Store UUID as a 32-char hex string in SQLite."""
    impl = String(36)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None:
            return str(value)
        return value

    def process_result_value(self, value, dialect):
        if value is not None:
            return uuid.UUID(value)
        return value


class JSONType(TypeDecorator):
    """Store JSON as text in SQLite."""
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None:
            return json.dumps(value)
        return value

    def process_result_value(self, value, dialect):
        if value is not None:
            return json.loads(value)
        return value


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "projects"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    instrument = Column(String, default="piano")
    tempo_bpm = Column(Integer, default=120)
    key_signature = Column(String, default="C major")
    time_signature = Column(String, default="4/4")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    sections = relationship("Section", back_populates="project", cascade="all, delete-orphan")
    arrangements = relationship("Arrangement", back_populates="project", cascade="all, delete-orphan")


class Section(Base):
    __tablename__ = "sections"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    project_id = Column(GUID(), ForeignKey("projects.id"), nullable=False)
    order_index = Column(Integer, nullable=False)
    name = Column(String, nullable=False)
    auto_detected = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    project = relationship("Project", back_populates="sections")
    takes = relationship("Take", back_populates="section", cascade="all, delete-orphan")


class Take(Base):
    __tablename__ = "takes"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    section_id = Column(GUID(), ForeignKey("sections.id"), nullable=False)
    take_number = Column(Integer, nullable=False)
    audio_path = Column(String)
    midi_path = Column(String)
    duration_seconds = Column(Float)
    quality_score = Column(Float)
    is_selected = Column(Boolean, default=False)
    similarity_score = Column(Float)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    section = relationship("Section", back_populates="takes")


class Arrangement(Base):
    __tablename__ = "arrangements"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    project_id = Column(GUID(), ForeignKey("projects.id"), nullable=False)
    name = Column(String, nullable=False)
    section_order = Column(JSONType(), default=list)
    score_pdf_path = Column(String)
    score_musicxml_path = Column(String)
    is_current = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    project = relationship("Project", back_populates="arrangements")


engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)


def init_db():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
