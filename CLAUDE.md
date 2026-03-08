# ComposerAI

## Project Overview

ComposerAI is a web application that listens to a composer's live ideation process, intelligently segments their playing into sections and iterations, transcribes audio to MIDI, and produces a publication-quality sheet music PDF. The composer works naturally — playing, revising, moving between sections — and ComposerAI captures the creative process and assembles the best version of the piece.

## Core Pipeline

```
Live Audio → Section/Iteration Detection → Audio-to-MIDI Transcription
  → Version Store → Arrangement Engine → Score Engraving → PDF Output
```

## Functional Requirements

### 1. Audio Capture & Streaming
- Capture live audio input from the browser (Web Audio API / MediaRecorder).
- Stream audio to the backend via WebSocket for real-time processing.
- Display a live waveform in the UI so the composer has visual feedback.

### 2. Audio-to-MIDI Transcription
- **Recommended starting point: Google's MT3 (Multi-Track Music Transcription)**, a T5-based seq2seq model capable of polyphonic, multi-instrument transcription with open-source weights. This also handles instrument detection natively.
- **Alternatives to evaluate if MT3 proves too heavy or inaccurate for this use case:**
  - Onsets and Frames (Google) — lighter, piano-specific, well-tested.
  - Basic Pitch (Spotify) — very fast, ONNX-compatible, good for low-latency/CPU-only deployment, but less accurate on dense polyphonic material.
  - Any newer open-source transcription model that has surpassed these — check the literature and use your judgment.
- The transcription model should run on audio chunks (not the full session) so that results are available incrementally.
- **Instrument detection:** Identify the instrument being played (piano, guitar, violin, etc.) either via MT3's built-in capabilities or a separate lightweight classifier. Use this to inform score formatting downstream.

### 3. Section Detection & Iteration Tracking
This is the core intelligence of the app. The system must distinguish between:
- **Section boundaries:** The composer moves from working on one part of the piece to a different part.
- **Iteration boundaries:** The composer replays/revises the same section (take 1, take 2, ...).

**Recommended approach (adapt as needed):**

**Layer 1 — Boundary detection:**
Detect pauses/silences (e.g., >2–3 seconds of low energy) as candidate segment boundaries. This is straightforward signal processing (energy thresholding, onset detection). Tune the silence threshold to avoid false positives from rests within a section.

**Layer 2 — Semantic grouping (same section vs. new section):**
Compare consecutive chunks to determine whether a new chunk is a repetition/revision of a previous section or a genuinely new section. Approaches to consider:
- Sequence similarity on extracted MIDI (edit distance on pitch sequences, Dynamic Time Warping on piano-roll representations).
- Embedding-based similarity: encode chunks with a music representation model (e.g., CLAP, or a contrastive model on piano-roll features) and measure cosine similarity.
- A small Siamese network trained on synthetic iteration pairs (take real pieces, split into sections, apply realistic perturbations — wrong notes, tempo drift, missing bars — to generate positive pairs). The MAESTRO dataset (available in the project) can be used to generate this training data.
- Any other approach that reliably clusters takes of the same section together.

**Critical fallback — manual override:**
Regardless of how well automatic detection works, the UI must always provide:
- A **"Next Section"** button the composer can press to manually signal a section boundary.
- A **"New Take"** button to explicitly mark "I'm replaying this section."
- The ability to retroactively correct section/take assignments in the arrangement view.

The automatic detection is a best-effort assist; the manual controls are the safety net. Both must work seamlessly together.

### 4. Version Store
- Store all detected sections and their takes (iterations) with:
  - Raw audio blob
  - Transcribed MIDI
  - Timestamp / ordering metadata
  - Quality metrics (see below)
  - Section similarity scores
- Use a relational data model: `Project → Sections → Takes`.
- Backend storage: PostgreSQL for metadata, S3-compatible object store (or local filesystem for MVP) for audio/MIDI blobs.

### 5. Arrangement Engine
Once sections and takes exist, the system should:

**Auto-select the best take per section**, scoring on:
- Rhythmic consistency (low tempo drift, stable inter-onset intervals)
- Note completeness (fewer dropped notes, hesitations, restarts)
- Musical expression / dynamics (harder to quantify — start with heuristics, evolve later)
- A combined quality score that ranks takes. Initially rule-based; can later incorporate a learned ranker if human preference data is collected.

**Arrange sections into a coherent piece:**
- Default ordering: chronological (order in which new sections first appeared).
- Optional: harmonic analysis (via music21) to suggest smooth transitions between sections based on key/chord compatibility.
- The composer has full manual control to reorder sections and swap takes (see UI below).

### 6. Score Engraving → PDF
- Convert the final arranged MIDI to a properly formatted musical score and export as PDF.
- **Recommended pipeline: MIDI → MusicXML (via `music21`) → LilyPond → PDF.**
  - `music21` handles quantization (snap to rhythmic grid), key/time signature inference, instrument-aware staff assignment (e.g., grand staff for piano, treble clef for violin).
  - LilyPond produces publication-quality engraved output.
  - **Alternative: MuseScore CLI** — more tolerant of messy input, slightly lower typographic quality. Use if LilyPond integration proves difficult.
  - If a better open-source engraving tool exists or emerges, use it.
- MIDI quantization is critical: raw transcription output will have micro-timing deviations that make scores unreadable. Quantize to an appropriate grid (16th or 32nd notes) before engraving. `music21.stream.quantize` or similar.
- Instrument detection from step 2 should feed into the engraving to select correct clefs, transpositions, staff configurations.

### 7. User Interface

**Main view — Live Session:**
- Live waveform display
- Current section indicator (auto-detected or manually set)
- Current take number
- "Next Section" and "New Take" manual override buttons
- Running list of detected sections and take counts

**Arrangement view — Piece Overview:**
- Timeline / card-based layout showing all sections in order
- Each section expandable to show all takes
- Audio playback for any take (listen before choosing)
- Drag-and-drop section reordering
- Take selector per section (radio buttons or click-to-select)
- Quality scores displayed per take
- "Generate Score" button → triggers engraving → PDF preview + download

**Score preview:**
- Embedded PDF viewer (pdf.js or similar)
- Option to download the PDF, MIDI, and MusicXML files

## Tech Stack (Recommended — adjust as needed)

- **Frontend:** React (Vite), Tailwind CSS, wavesurfer.js for waveform display, pdf.js for score preview, WebSocket client for audio streaming.
- **Backend:** Python, FastAPI, WebSocket endpoint for audio ingestion, background workers for transcription and analysis.
- **ML / Audio:** MT3 (or alternative) for transcription, librosa/torchaudio for audio processing, music21 for music theory operations.
- **Engraving:** LilyPond (or MuseScore CLI).
- **Storage:** PostgreSQL + filesystem/S3 for blobs.
- **Deployment (later):** Dockerized services. GPU needed for transcription inference (T4 sufficient). Frontend on any static host.

## Data Available

- **MAESTRO dataset** (MIDI and audio pairs of piano performances) is available for training/fine-tuning/evaluation. Located at [specify path or note to download].
- Use MAESTRO for:
  - Evaluating transcription accuracy
  - Generating synthetic section/iteration training pairs for the similarity model
  - Testing the full pipeline end-to-end

## Build Priority

1. **Audio capture + silence-based chunking** — get audio flowing from browser to backend, segmented into chunks.
2. **MIDI transcription on chunks** — integrate MT3 or chosen model, get MIDI output per chunk.
3. **Manual section/take UI** — let the composer mark sections and select takes via the interface.
4. **Engraving pipeline** — MIDI → music21 → LilyPond → PDF, with instrument-aware formatting.
5. **Automatic section/iteration detection** — implement and tune the similarity-based grouping system.
6. **Arrangement intelligence** — quality scoring, ordering suggestions, the "AI assistant" layer.

Steps 1–4 produce a usable tool. Steps 5–6 add the intelligence.

## Guiding Principles

- **The composer's intent is sacred.** Automatic detection should assist, never override. Manual controls must always be available and responsive.
- **Ship incrementally.** A working manual tool is infinitely better than a broken automatic one. Build the manual path first, then layer automation on top.
- **Evaluate alternatives.** The models and tools recommended here reflect the current state of the art as of early 2025. If you find something better — a newer transcription model, a superior engraving library, a more elegant section detection method — use it and document why.
- **Keep the pipeline modular.** Each stage (capture → transcription → detection → arrangement → engraving) should be a clean, swappable component. This makes it easy to upgrade individual parts without rewriting the system.
