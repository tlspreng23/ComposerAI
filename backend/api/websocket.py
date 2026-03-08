import json
import logging
import shutil
import uuid as _uuid
from pathlib import Path
from uuid import UUID

import soundfile as sf

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from config import SAMPLE_RATE
from database import Section, Take, SessionLocal
from services.audio_processing import AudioBuffer, save_audio_chunk
from services.quality_scoring import compute_quality_score
from services.section_detection import classify_chunk
from services.transcription import get_transcriber
from utils.midi_utils import append_midi_notes, append_audio_files, get_note_sequence
from utils.storage import ensure_dirs, get_midi_path, get_audio_path

logger = logging.getLogger(__name__)

router = APIRouter()


class RecordingSession:
    """State machine for a recording session.

    States:
        AWAITING_CLASSIFICATION: No active section. Next chunk will be classified
            against all existing sections to determine if it's a retake or new section.
        RECORDING_SECTION: Actively recording into a section. Continuation chunks
            (max_duration) append to the current take without re-classifying.

    Transitions:
        AWAITING + chunk → classify → RECORDING_SECTION
        RECORDING + max_duration → append to current section → RECORDING
        RECORDING + silence_boundary → finalize take → AWAITING
        RECORDING + next_section → finalize take → AWAITING (force_new on next)
    """

    def __init__(self, project_id: UUID, db):
        self.project_id = project_id
        self.db = db
        self.current_section_id: UUID | None = None
        self.current_take_number: int = 0
        self.section_accumulated_duration: float = 0.0  # Duration within current section
        self.session_accumulated_duration: float = 0.0   # Total session time (for piano roll)
        self.awaiting_classification: bool = True         # Start by classifying first chunk
        self.force_new_section: bool = False              # "Next Section" override


def _transcribe_chunk(project_id, audio_chunk):
    """Save audio to temp file, transcribe to temp MIDI. Returns (temp_audio, temp_midi) paths."""
    transcriber = get_transcriber()
    ensure_dirs(project_id)

    temp_id = _uuid.uuid4()
    temp_audio = str(get_audio_path(project_id, temp_id, 0))
    Path(temp_audio).parent.mkdir(parents=True, exist_ok=True)
    sf.write(temp_audio, audio_chunk, SAMPLE_RATE)

    temp_midi = str(get_midi_path(project_id, temp_id, 0))
    Path(temp_midi).parent.mkdir(parents=True, exist_ok=True)

    transcriber.transcribe(temp_audio, temp_midi)
    return temp_audio, temp_midi


def _cleanup_temp(*paths):
    """Remove temporary files and empty parent dirs."""
    for p in paths:
        path = Path(p)
        if path.exists():
            path.unlink()
        parent = path.parent
        if parent.exists() and not list(parent.iterdir()):
            try:
                parent.rmdir()
            except OSError:
                pass


def process_classified_chunk(session: RecordingSession, audio_chunk):
    """Transcribe chunk, classify against existing sections, create/assign section.

    Used when starting a new segment (first chunk, or after silence boundary).
    """
    chunk_duration = len(audio_chunk) / SAMPLE_RATE

    try:
        temp_audio, temp_midi = _transcribe_chunk(session.project_id, audio_chunk)
    except Exception as e:
        logger.error("Transcription failed: %s", e)
        return None

    # Extract notes for piano roll (with absolute session time offset)
    chunk_notes = get_note_sequence(temp_midi)
    for n in chunk_notes:
        n["start"] += session.session_accumulated_duration
        n["end"] += session.session_accumulated_duration

    # Classify: which section does this chunk belong to?
    if session.force_new_section:
        classification = {
            "section_id": None,
            "section_name": None,
            "take_number": 1,
            "is_new_section": True,
            "similarity": None,
        }
        session.force_new_section = False
    else:
        classification = classify_chunk(session.db, session.project_id, temp_midi)

    # Quality score
    quality = compute_quality_score(temp_midi)

    # Create or get section
    if classification["is_new_section"]:
        max_idx = (
            session.db.query(Section.order_index)
            .filter(Section.project_id == session.project_id)
            .order_by(Section.order_index.desc())
            .first()
        )
        order_index = (max_idx[0] + 1) if max_idx else 0
        section_name = classification["section_name"] or f"Section {chr(65 + order_index)}"
        section = Section(
            project_id=session.project_id,
            order_index=order_index,
            name=section_name,
            auto_detected=True,
        )
        session.db.add(section)
        session.db.commit()
        session.db.refresh(section)
        section_id = section.id
        take_number = 1
    else:
        section_id = UUID(classification["section_id"])
        take_number = classification["take_number"]

    # Copy temp files to final location
    final_audio = str(get_audio_path(session.project_id, section_id, take_number))
    final_midi = str(get_midi_path(session.project_id, section_id, take_number))
    Path(final_audio).parent.mkdir(parents=True, exist_ok=True)
    Path(final_midi).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(temp_audio, final_audio)
    shutil.copy2(temp_midi, final_midi)
    _cleanup_temp(temp_audio, temp_midi)

    # Create take record
    take = Take(
        section_id=section_id,
        take_number=take_number,
        audio_path=final_audio,
        midi_path=final_midi,
        duration_seconds=chunk_duration,
        quality_score=quality["overall_score"],
        similarity_score=classification.get("similarity"),
        is_selected=(take_number == 1),
    )
    session.db.add(take)
    session.db.commit()
    session.db.refresh(take)

    # Update session state → now in RECORDING_SECTION mode
    session.current_section_id = section_id
    session.current_take_number = take_number
    session.section_accumulated_duration = chunk_duration
    session.session_accumulated_duration += chunk_duration
    session.awaiting_classification = False

    section_obj = session.db.query(Section).filter(Section.id == section_id).first()

    return {
        "type": "chunk_result",
        "section_id": str(section_id),
        "section_name": section_obj.name if section_obj else classification.get("section_name", "Unknown"),
        "take_number": take_number,
        "take_id": str(take.id),
        "is_new_section": classification["is_new_section"],
        "similarity_score": classification.get("similarity"),
        "quality_score": quality["overall_score"],
        "quality_detail": quality,
        "duration_seconds": round(chunk_duration, 2),
        "notes": chunk_notes,
    }


def process_continuation_chunk(session: RecordingSession, audio_chunk):
    """Append chunk to current section's take without re-classifying.

    Used for max_duration extractions while playing continuously.
    """
    chunk_duration = len(audio_chunk) / SAMPLE_RATE
    section_id = session.current_section_id
    take_number = session.current_take_number

    if section_id is None:
        # Shouldn't happen, but fall back to classification
        return process_classified_chunk(session, audio_chunk)

    try:
        temp_audio, temp_midi = _transcribe_chunk(session.project_id, audio_chunk)
    except Exception as e:
        logger.error("Transcription failed: %s", e)
        return None

    # Extract notes with absolute session time offset
    chunk_notes = get_note_sequence(temp_midi)
    for n in chunk_notes:
        n["start"] += session.session_accumulated_duration
        n["end"] += session.session_accumulated_duration

    # Append to the accumulated take files
    final_audio = str(get_audio_path(session.project_id, section_id, take_number))
    final_midi = str(get_midi_path(session.project_id, section_id, take_number))

    if Path(final_audio).exists():
        append_audio_files(final_audio, audio_chunk, SAMPLE_RATE)
    else:
        Path(final_audio).parent.mkdir(parents=True, exist_ok=True)
        sf.write(final_audio, audio_chunk, SAMPLE_RATE)

    if Path(final_midi).exists():
        append_midi_notes(final_midi, temp_midi, session.section_accumulated_duration)
    else:
        Path(final_midi).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(temp_midi, final_midi)

    _cleanup_temp(temp_audio, temp_midi)

    session.section_accumulated_duration += chunk_duration
    session.session_accumulated_duration += chunk_duration

    # Compute quality on full accumulated MIDI
    quality = compute_quality_score(final_midi)

    # Update take record
    take = (
        session.db.query(Take)
        .filter(Take.section_id == section_id, Take.take_number == take_number)
        .first()
    )
    if take:
        take.duration_seconds = session.section_accumulated_duration
        take.quality_score = quality["overall_score"]
        session.db.commit()

    section_obj = session.db.query(Section).filter(Section.id == section_id).first()

    return {
        "type": "chunk_result",
        "section_id": str(section_id),
        "section_name": section_obj.name if section_obj else "Unknown",
        "take_number": take_number,
        "take_id": str(take.id) if take else None,
        "is_new_section": False,
        "similarity_score": None,
        "quality_score": quality["overall_score"],
        "quality_detail": quality,
        "duration_seconds": round(session.section_accumulated_duration, 2),
        "notes": chunk_notes,
    }


def process_chunk(session: RecordingSession, audio_chunk, reason: str):
    """Route chunk to the correct handler based on session state and extraction reason.

    State machine:
        awaiting_classification + any reason     → classify (may create new section or retake)
        recording + max_duration                 → continuation (append to current section)
        recording + silence_boundary             → continuation (finalize), then set awaiting
    """
    if session.awaiting_classification:
        return process_classified_chunk(session, audio_chunk)

    # Currently recording into a section
    result = process_continuation_chunk(session, audio_chunk)

    if reason == "silence_boundary":
        # After processing this chunk, next audio will need classification
        session.awaiting_classification = True

    return result


@router.websocket("/ws/audio/{project_id}")
async def audio_websocket(websocket: WebSocket, project_id: UUID):
    await websocket.accept()
    logger.info("WebSocket connected for project %s", project_id)

    buffer = AudioBuffer(sr=SAMPLE_RATE)
    db = SessionLocal()
    ensure_dirs(project_id)

    session = RecordingSession(project_id, db)

    try:
        while True:
            data = await websocket.receive()

            if "text" in data:
                msg = json.loads(data["text"])
                msg_type = msg.get("type")

                if msg_type == "next_section":
                    # Finalize current chunk, then force next to be a new section
                    chunk = buffer.force_extract()
                    if chunk is not None:
                        # Process as continuation to finalize current section
                        result = await _run_in_executor(
                            process_continuation_chunk, session, chunk
                        )
                        if result:
                            await websocket.send_json(result)
                    # Next chunk will be classified as a forced new section
                    session.awaiting_classification = True
                    session.force_new_section = True
                    await websocket.send_json({
                        "type": "section_started",
                        "message": "Next chunk will start a new section",
                    })

                elif msg_type == "stop":
                    chunk = buffer.flush()
                    if chunk is not None:
                        # If we're mid-section, finalize; if awaiting, classify
                        reason = "max_duration"  # Treat stop as continuation
                        result = await _run_in_executor(
                            process_chunk, session, chunk, reason
                        )
                        if result:
                            await websocket.send_json(result)
                    await websocket.send_json({"type": "stopped"})
                    break

            elif "bytes" in data:
                buffer.append(data["bytes"])
                extraction = buffer.try_extract_chunk()
                if extraction is not None:
                    chunk, reason = extraction
                    result = await _run_in_executor(
                        process_chunk, session, chunk, reason
                    )
                    if result:
                        await websocket.send_json(result)

    except (WebSocketDisconnect, RuntimeError):
        logger.info("WebSocket disconnected for project %s", project_id)
        chunk = buffer.flush()
        if chunk is not None:
            try:
                process_chunk(session, chunk, "max_duration")
            except Exception:
                pass
    finally:
        db.close()


async def _run_in_executor(fn, *args):
    """Run a synchronous function in a thread pool."""
    import asyncio
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, fn, *args)
