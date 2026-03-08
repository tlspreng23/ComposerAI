import numpy as np

from utils.midi_utils import get_note_sequence


def compute_quality_score(midi_path: str) -> dict:
    """Compute a quality score for a MIDI take.

    Returns dict with individual metrics and overall score (0-1).
    """
    notes = get_note_sequence(midi_path)

    if len(notes) < 2:
        return {
            "rhythm_consistency": 0.0,
            "note_completeness": 0.0,
            "dynamics_variance": 0.0,
            "tempo_stability": 0.0,
            "overall_score": 0.0,
        }

    rhythm = _rhythm_consistency(notes)
    completeness = _note_completeness(notes)
    dynamics = _dynamics_score(notes)
    tempo = _tempo_stability(notes)

    overall = 0.4 * rhythm + 0.3 * completeness + 0.2 * dynamics + 0.1 * tempo

    return {
        "rhythm_consistency": round(rhythm, 3),
        "note_completeness": round(completeness, 3),
        "dynamics_variance": round(dynamics, 3),
        "tempo_stability": round(tempo, 3),
        "overall_score": round(overall, 3),
    }


def _rhythm_consistency(notes: list[dict]) -> float:
    """Score based on regularity of inter-onset intervals."""
    onsets = [n["start"] for n in notes]
    iois = np.diff(onsets)
    iois = iois[iois > 0.01]  # Filter out simultaneous notes (chords)
    if len(iois) < 2:
        return 0.5
    cv = np.std(iois) / np.mean(iois) if np.mean(iois) > 0 else 1.0
    return 1.0 / (1.0 + cv)


def _note_completeness(notes: list[dict]) -> float:
    """Score based on ratio of reasonably-lengthed notes (not too short)."""
    durations = [n["duration"] for n in notes]
    short_threshold = 0.03  # 30ms
    short_count = sum(1 for d in durations if d < short_threshold)
    return 1.0 - (short_count / len(durations))


def _dynamics_score(notes: list[dict]) -> float:
    """Score based on velocity standard deviation being in an ideal range."""
    velocities = [n["velocity"] for n in notes]
    std = np.std(velocities)
    # Ideal std range: 15-30 (some expression, not chaotic)
    if 15 <= std <= 30:
        return 1.0
    elif std < 15:
        return std / 15.0
    else:
        return max(0.0, 1.0 - (std - 30) / 50.0)


def _tempo_stability(notes: list[dict]) -> float:
    """Score based on consistency of local tempo estimates."""
    onsets = [n["start"] for n in notes]
    iois = np.diff(onsets)
    iois = iois[iois > 0.05]  # Filter chords and very short gaps
    if len(iois) < 4:
        return 0.5

    # Compute local tempo in windows
    window = max(4, len(iois) // 4)
    tempos = []
    for i in range(0, len(iois) - window + 1, window):
        mean_ioi = np.mean(iois[i : i + window])
        if mean_ioi > 0:
            tempos.append(60.0 / mean_ioi)

    if len(tempos) < 2:
        return 0.5
    cv = np.std(tempos) / np.mean(tempos) if np.mean(tempos) > 0 else 1.0
    return 1.0 / (1.0 + cv)
