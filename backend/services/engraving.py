import logging
import shutil
import subprocess
from pathlib import Path
from uuid import UUID

from sqlalchemy.orm import Session

from config import DEFAULT_QUANTIZE_GRID, LILYPOND_BIN, MUSICXML2LY_BIN
from database import Arrangement
from services.arrangement import create_arrangement_midi
from utils.storage import get_score_path

logger = logging.getLogger(__name__)


def quantize_to_musicxml(
    midi_path: str,
    musicxml_path: str,
    instrument: str = "piano",
    grid: str = DEFAULT_QUANTIZE_GRID,
) -> str:
    """Quantize MIDI and export to MusicXML using music21.

    Returns path to the MusicXML file.
    """
    import music21

    score = music21.converter.parse(midi_path)

    # Quantize
    if grid == "8th":
        quarter_length = 0.5
    elif grid == "16th":
        quarter_length = 0.25
    elif grid == "32nd":
        quarter_length = 0.125
    else:
        quarter_length = 0.25

    score.quantize(quarterLengthDivisors=(int(1 / quarter_length),), inPlace=True)

    # Analyze and set key signature
    key = score.analyze("key")
    for part in score.parts:
        part.insert(0, key)

    # Set instrument name
    for part in score.parts:
        part.partName = instrument.title()

    score.write("musicxml", fp=musicxml_path)
    logger.info("MusicXML written: %s", musicxml_path)
    return musicxml_path


def musicxml_to_ly(musicxml_path: str, ly_path: str) -> str:
    """Convert MusicXML to LilyPond format using musicxml2ly (ships with LilyPond)."""
    result = subprocess.run(
        [MUSICXML2LY_BIN, "--output=" + ly_path, str(musicxml_path)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        logger.error("musicxml2ly error: %s", result.stderr)
        raise RuntimeError(f"musicxml2ly failed: {result.stderr}")
    logger.info("LilyPond file written: %s", ly_path)
    return ly_path


def lily_to_pdf(lily_path: str, pdf_path: str) -> str:
    """Convert a LilyPond .ly file to PDF using the lilypond CLI."""
    result = subprocess.run(
        [LILYPOND_BIN, "--pdf", "-o", str(Path(pdf_path).with_suffix("")), str(lily_path)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        logger.error("LilyPond error: %s", result.stderr)
        raise RuntimeError(f"LilyPond failed: {result.stderr}")
    logger.info("PDF generated: %s", pdf_path)
    return pdf_path


def engrave_score(
    db: Session,
    arrangement_id: UUID,
    instrument: str = "piano",
    grid: str = DEFAULT_QUANTIZE_GRID,
) -> dict:
    """Full engraving pipeline: arrangement MIDI -> MusicXML -> musicxml2ly -> LilyPond -> PDF."""
    arrangement = db.query(Arrangement).filter(Arrangement.id == arrangement_id).first()
    if not arrangement:
        raise ValueError(f"Arrangement {arrangement_id} not found")

    project_id = arrangement.project_id

    # Build combined MIDI with section boundaries
    combined_midi, section_boundaries = create_arrangement_midi_with_boundaries(
        db,
        project_id,
        section_order=arrangement.section_order,
    )

    # Step 1: MIDI -> MusicXML (via music21 quantization)
    musicxml_tmp = str(Path(combined_midi).with_suffix(".musicxml"))
    quantize_to_musicxml(combined_midi, musicxml_tmp, instrument=instrument, grid=grid)

    # Step 2: MusicXML -> LilyPond (via musicxml2ly)
    ly_path = str(Path(combined_midi).with_suffix(".ly"))
    try:
        musicxml_to_ly(musicxml_tmp, ly_path)
    except (RuntimeError, FileNotFoundError) as e:
        logger.warning("musicxml2ly failed (%s), will try direct lilypond", e)
        ly_path = None

    # Step 3: LilyPond -> PDF
    pdf_path = str(get_score_path(project_id, arrangement_id, "pdf"))
    musicxml_out = str(get_score_path(project_id, arrangement_id, "musicxml"))

    # Copy musicxml to final location (shutil.copy2 is safer than rename across filesystems)
    shutil.copy2(musicxml_tmp, musicxml_out)

    if ly_path and Path(ly_path).exists():
        try:
            lily_to_pdf(ly_path, pdf_path)
        except (RuntimeError, FileNotFoundError) as e:
            logger.warning("PDF generation failed (%s), MusicXML still available", e)
            pdf_path = None
    else:
        pdf_path = None

    # Update arrangement record
    arrangement.score_pdf_path = pdf_path
    arrangement.score_musicxml_path = musicxml_out
    db.commit()

    return {
        "pdf_path": pdf_path,
        "musicxml_path": musicxml_out,
        "midi_path": combined_midi,
    }


def create_arrangement_midi_with_boundaries(
    db: Session,
    project_id: UUID,
    section_order: list[dict] | None = None,
    take_selections: dict[str, str] | None = None,
) -> tuple[str, list[float]]:
    """Same as create_arrangement_midi but also returns section start times."""
    from database import Section, Take
    from utils.midi_utils import concatenate_midi_files
    from utils.storage import ensure_dirs, get_scores_dir
    import pretty_midi

    ensure_dirs(project_id)

    if take_selections is None:
        from services.arrangement import auto_select_best_takes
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

    # Calculate section boundaries (start times)
    boundaries = []
    offset = 0.0
    for path in midi_paths:
        boundaries.append(offset)
        pm = pretty_midi.PrettyMIDI(str(path))
        offset += pm.get_end_time() + 0.5  # 0.5s gap between sections

    output_path = get_scores_dir(project_id) / "arrangement_combined.mid"
    concatenate_midi_files(midi_paths, str(output_path))

    return str(output_path), boundaries
