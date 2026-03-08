import numpy as np
import librosa
import soundfile as sf

from config import SAMPLE_RATE, SILENCE_THRESHOLD_DB, MIN_SILENCE_SEC, SECTION_SILENCE_SEC
from utils.storage import get_audio_path, ensure_dirs


def detect_silence(
    audio: np.ndarray,
    sr: int = SAMPLE_RATE,
    threshold_db: float = SILENCE_THRESHOLD_DB,
    min_silence_sec: float = MIN_SILENCE_SEC,
) -> list[tuple[float, float]]:
    """Detect silence regions in audio using RMS energy.

    Returns list of (start_sec, end_sec) tuples for silence regions.
    """
    frame_length = 2048
    hop_length = 512
    rms = librosa.feature.rms(y=audio, frame_length=frame_length, hop_length=hop_length)[0]
    rms_db = librosa.amplitude_to_db(rms, ref=np.max)

    is_silent = rms_db < threshold_db
    silence_regions = []
    in_silence = False
    start_frame = 0

    for i, silent in enumerate(is_silent):
        if silent and not in_silence:
            in_silence = True
            start_frame = i
        elif not silent and in_silence:
            in_silence = False
            start_sec = librosa.frames_to_time(start_frame, sr=sr, hop_length=hop_length)
            end_sec = librosa.frames_to_time(i, sr=sr, hop_length=hop_length)
            if end_sec - start_sec >= min_silence_sec:
                silence_regions.append((start_sec, end_sec))

    # Handle trailing silence
    if in_silence:
        end_sec = librosa.frames_to_time(len(is_silent), sr=sr, hop_length=hop_length)
        start_sec = librosa.frames_to_time(start_frame, sr=sr, hop_length=hop_length)
        if end_sec - start_sec >= min_silence_sec:
            silence_regions.append((start_sec, end_sec))

    return silence_regions


def split_at_silences(
    audio: np.ndarray,
    sr: int = SAMPLE_RATE,
) -> list[np.ndarray]:
    """Split audio into chunks at silence boundaries."""
    regions = detect_silence(audio, sr)
    if not regions:
        return [audio]

    chunks = []
    prev_end = 0
    for start_sec, end_sec in regions:
        start_sample = int(start_sec * sr)
        end_sample = int(end_sec * sr)
        chunk = audio[prev_end:start_sample]
        if len(chunk) > sr:  # At least 1 second
            chunks.append(chunk)
        prev_end = end_sample

    # Trailing audio after last silence
    if prev_end < len(audio):
        chunk = audio[prev_end:]
        if len(chunk) > sr:
            chunks.append(chunk)

    return chunks


def save_audio_chunk(
    project_id,
    section_id,
    take_number: int,
    audio: np.ndarray,
    sr: int = SAMPLE_RATE,
) -> str:
    """Save an audio chunk to disk as WAV. Returns the file path."""
    ensure_dirs(project_id)
    path = get_audio_path(project_id, section_id, take_number)
    sf.write(str(path), audio, sr)
    return str(path)


class AudioBuffer:
    """Accumulates streaming audio and emits chunks on silence boundaries."""

    def __init__(self, sr: int = SAMPLE_RATE, max_chunk_sec: float = 10.0):
        self.sr = sr
        self.buffer = np.array([], dtype=np.float32)
        self._min_chunk_samples = sr * 2  # At least 2 seconds
        self._max_chunk_samples = int(sr * max_chunk_sec)

    def append(self, audio_bytes: bytes) -> None:
        samples = np.frombuffer(audio_bytes, dtype=np.float32)
        self.buffer = np.concatenate([self.buffer, samples])

    def try_extract_chunk(self) -> tuple[np.ndarray, str] | None:
        """Check for silence or max duration and extract a chunk.

        Returns (chunk, reason) where reason is "silence_boundary" or "max_duration",
        or None if no chunk is ready.
        """
        if len(self.buffer) < self._min_chunk_samples:
            return None

        # Try silence-based splitting first
        regions = detect_silence(self.buffer, self.sr)
        if regions:
            start_sec, end_sec = regions[-1]
            silence_duration = end_sec - start_sec
            split_sample = int(end_sec * self.sr)
            if split_sample >= self._min_chunk_samples:
                chunk = self.buffer[:split_sample]
                self.buffer = self.buffer[split_sample:]
                reason = "silence_boundary" if silence_duration >= SECTION_SILENCE_SEC else "max_duration"
                return (chunk, reason)

        # Fallback: force extract if buffer exceeds max duration
        if len(self.buffer) >= self._max_chunk_samples:
            chunk = self.buffer[:self._max_chunk_samples]
            self.buffer = self.buffer[self._max_chunk_samples:]
            return (chunk, "max_duration")

        return None

    def force_extract(self) -> np.ndarray | None:
        """Force-extract whatever is in the buffer (for manual section/take triggers)."""
        if len(self.buffer) > self.sr:  # At least 1 second
            chunk = self.buffer
            self.buffer = np.array([], dtype=np.float32)
            return chunk
        return None

    def flush(self) -> np.ndarray | None:
        """Return remaining buffer content."""
        if len(self.buffer) > self.sr:
            chunk = self.buffer
            self.buffer = np.array([], dtype=np.float32)
            return chunk
        return None

    def reset(self) -> None:
        self.buffer = np.array([], dtype=np.float32)
