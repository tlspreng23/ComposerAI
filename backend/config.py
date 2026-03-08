import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage" / "projects"

DB_PATH = BASE_DIR / "storage" / "composer_ai.db"
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{DB_PATH}",
)

# Audio settings
SAMPLE_RATE = 44100
SILENCE_THRESHOLD_DB = -40
MIN_SILENCE_SEC = 2.5
AUDIO_CHUNK_SIZE = 4096
SECTION_SILENCE_SEC = 2.0  # Silence duration that triggers a new section boundary

# Section detection
SIMILARITY_THRESHOLD = 0.65
HISTOGRAM_WEIGHT = 0.4
DTW_WEIGHT = 0.6

# Quantization
DEFAULT_QUANTIZE_GRID = "16th"

# LilyPond CLI (replaces MuseScore)
LILYPOND_BIN = os.getenv("LILYPOND_BIN", "lilypond")
MUSICXML2LY_BIN = os.getenv("MUSICXML2LY_BIN", "musicxml2ly")
