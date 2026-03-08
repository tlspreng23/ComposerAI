import logging
from pathlib import Path

import librosa
import numpy as np

logger = logging.getLogger(__name__)

_transcriber = None


class BasicPitchTranscriber:
    """Audio-to-MIDI transcription using Basic Pitch (Spotify).

    This is used as the primary transcriber since MT3 requires complex
    JAX/T5X setup. Basic Pitch works reliably out of the box.
    """

    def __init__(self):
        self._predict = None
        self._model_path = None

    def _ensure_model(self):
        if self._predict is not None:
            return
        from basic_pitch.inference import predict
        from basic_pitch import ICASSP_2022_MODEL_PATH
        self._predict = predict
        # Use the ONNX model (TF saved model has version compat issues)
        onnx_path = str(ICASSP_2022_MODEL_PATH) + ".onnx"
        self._model_path = onnx_path
        logger.info("Basic Pitch model loaded (ONNX): %s", onnx_path)

    def transcribe(self, audio_path: str, output_midi_path: str) -> str:
        """Transcribe audio file to MIDI.

        Args:
            audio_path: Path to input WAV file.
            output_midi_path: Path to write output MIDI file.

        Returns:
            Path to the generated MIDI file.
        """
        self._ensure_model()

        model_output, midi_data, note_events = self._predict(
            str(audio_path),
            self._model_path,
            onset_threshold=0.5,
            frame_threshold=0.3,
            minimum_note_length=58,  # ms
        )

        midi_data.write(str(output_midi_path))
        logger.info("Transcribed %s -> %s", audio_path, output_midi_path)
        return str(output_midi_path)

    def transcribe_array(
        self,
        audio: np.ndarray,
        sr: int,
        output_midi_path: str,
    ) -> str:
        """Transcribe a numpy audio array to MIDI."""
        self._ensure_model()

        # Basic Pitch expects 22050 Hz mono
        if sr != 22050:
            audio = librosa.resample(audio, orig_sr=sr, target_sr=22050)

        model_output, midi_data, note_events = self._predict(
            audio,
            self._model_path,
            onset_threshold=0.5,
            frame_threshold=0.3,
            minimum_note_length=58,
        )

        midi_data.write(str(output_midi_path))
        return str(output_midi_path)


def get_transcriber() -> BasicPitchTranscriber:
    global _transcriber
    if _transcriber is None:
        _transcriber = BasicPitchTranscriber()
    return _transcriber
