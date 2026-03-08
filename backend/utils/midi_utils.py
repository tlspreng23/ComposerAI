import numpy as np
import pretty_midi
import soundfile as sf


def midi_to_piano_roll(midi_path: str, fs: int = 10) -> np.ndarray:
    """Convert a MIDI file to a piano roll at the given frame rate.

    Returns an (88, T) array with velocity values for piano keys 21-108.
    """
    pm = pretty_midi.PrettyMIDI(str(midi_path))
    roll = pm.get_piano_roll(fs=fs)  # (128, T)
    # Trim to piano range A0 (21) - C8 (108)
    return roll[21:109, :]


def extract_pitch_histogram(midi_path: str) -> np.ndarray:
    """88-dim normalised histogram of pitch classes weighted by duration."""
    pm = pretty_midi.PrettyMIDI(str(midi_path))
    hist = np.zeros(88)
    for instrument in pm.instruments:
        if instrument.is_drum:
            continue
        for note in instrument.notes:
            idx = note.pitch - 21
            if 0 <= idx < 88:
                hist[idx] += note.end - note.start
    total = hist.sum()
    if total > 0:
        hist /= total
    return hist


def concatenate_midi_files(midi_paths: list[str], output_path: str) -> str:
    """Concatenate multiple MIDI files sequentially into one."""
    combined = pretty_midi.PrettyMIDI()
    piano = pretty_midi.Instrument(program=0, name="Piano")
    offset = 0.0

    for path in midi_paths:
        pm = pretty_midi.PrettyMIDI(str(path))
        for instrument in pm.instruments:
            for note in instrument.notes:
                new_note = pretty_midi.Note(
                    velocity=note.velocity,
                    pitch=note.pitch,
                    start=note.start + offset,
                    end=note.end + offset,
                )
                piano.notes.append(new_note)
        duration = pm.get_end_time()
        offset += duration + 0.5  # Small gap between sections

    combined.instruments.append(piano)
    combined.write(str(output_path))
    return str(output_path)


def append_midi_notes(base_path: str, new_path: str, time_offset: float) -> None:
    """Append notes from new_path into base_path MIDI file with a time offset."""
    base = pretty_midi.PrettyMIDI(str(base_path))
    new = pretty_midi.PrettyMIDI(str(new_path))

    if not base.instruments:
        base.instruments.append(pretty_midi.Instrument(program=0, name="Piano"))
    target = base.instruments[0]

    for instrument in new.instruments:
        for note in instrument.notes:
            target.notes.append(pretty_midi.Note(
                velocity=note.velocity,
                pitch=note.pitch,
                start=note.start + time_offset,
                end=note.end + time_offset,
            ))

    base.write(str(base_path))


def append_audio_files(base_path: str, new_audio: np.ndarray, sr: int) -> None:
    """Append new audio samples to an existing WAV file."""
    existing, existing_sr = sf.read(str(base_path))
    combined = np.concatenate([existing, new_audio])
    sf.write(str(base_path), combined, sr)


def get_note_sequence(midi_path: str) -> list[dict]:
    """Extract a list of note dicts from a MIDI file."""
    pm = pretty_midi.PrettyMIDI(str(midi_path))
    notes = []
    for instrument in pm.instruments:
        if instrument.is_drum:
            continue
        for note in instrument.notes:
            notes.append({
                "pitch": note.pitch,
                "start": note.start,
                "end": note.end,
                "velocity": note.velocity,
                "duration": note.end - note.start,
            })
    notes.sort(key=lambda n: n["start"])
    return notes
