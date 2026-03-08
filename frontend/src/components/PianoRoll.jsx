import { useRef, useEffect, useCallback } from 'react';

const MIDI_LOW = 21;   // A0
const MIDI_HIGH = 108;  // C8
const NUM_KEYS = MIDI_HIGH - MIDI_LOW + 1;
const PIXELS_PER_SECOND = 60;
const CANVAS_HEIGHT = 200;

// Section colors for note rendering
const SECTION_COLORS = [
  '#3B82F6', // blue
  '#22C55E', // green
  '#EF4444', // red
  '#A855F7', // purple
  '#F97316', // orange
  '#06B6D4', // cyan
];

function isBlackKey(midi) {
  const note = midi % 12;
  return [1, 3, 6, 8, 10].includes(note);
}

function pitchToY(pitch, minPitch, maxPitch, height) {
  // Map pitch range to canvas height (high pitches at top)
  const range = maxPitch - minPitch || 1;
  return height - ((pitch - minPitch) / range) * height;
}

export default function PianoRoll({ notes = [], recording = false }) {
  const canvasRef = useRef(null);
  const containerRef = useRef(null);

  const draw = useCallback(() => {
    const canvas = canvasRef.current;
    const container = containerRef.current;
    if (!canvas || !container) return;

    const ctx = canvas.getContext('2d');
    const width = container.clientWidth;

    // Set actual pixel resolution to match display size
    canvas.width = width;
    canvas.height = CANVAS_HEIGHT;

    // Background
    ctx.fillStyle = '#1E293B';
    ctx.fillRect(0, 0, width, CANVAS_HEIGHT);

    if (notes.length === 0) {
      ctx.fillStyle = '#64748B';
      ctx.font = '14px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(
        recording ? 'MIDI notes will appear here as you play...' : 'Start recording to see notes',
        width / 2,
        CANVAS_HEIGHT / 2
      );
      return;
    }

    // Compute pitch range from actual notes (with padding)
    const pitches = notes.map(n => n.pitch);
    const minPitch = Math.max(MIDI_LOW, Math.min(...pitches) - 3);
    const maxPitch = Math.min(MIDI_HIGH, Math.max(...pitches) + 3);
    const pitchRange = maxPitch - minPitch;
    const noteHeight = Math.max(3, Math.min(12, CANVAS_HEIGHT / pitchRange));

    // Draw pitch grid lines for C notes
    for (let p = minPitch; p <= maxPitch; p++) {
      if (p % 12 === 0) {
        const y = pitchToY(p, minPitch, maxPitch, CANVAS_HEIGHT);
        ctx.strokeStyle = '#334155';
        ctx.lineWidth = 0.5;
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(width, y);
        ctx.stroke();
        // Label
        const octave = Math.floor(p / 12) - 1;
        ctx.fillStyle = '#475569';
        ctx.font = '10px sans-serif';
        ctx.textAlign = 'left';
        ctx.fillText(`C${octave}`, 2, y - 2);
      }
    }

    // Auto-scroll: show the most recent portion
    const maxTime = Math.max(...notes.map(n => n.end));
    const visibleDuration = width / PIXELS_PER_SECOND;
    const timeOffset = Math.max(0, maxTime - visibleDuration + 1);

    // Draw time grid
    const startSec = Math.floor(timeOffset);
    for (let t = startSec; t < timeOffset + visibleDuration + 1; t++) {
      const x = (t - timeOffset) * PIXELS_PER_SECOND;
      if (x < 0 || x > width) continue;
      ctx.strokeStyle = t % 5 === 0 ? '#334155' : '#1E293B';
      ctx.lineWidth = t % 5 === 0 ? 0.8 : 0.3;
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, CANVAS_HEIGHT);
      ctx.stroke();
    }

    // Group notes by section (using section boundaries from results)
    // For now, color all notes the same — section detection happens on backend
    const noteColor = SECTION_COLORS[0];

    for (const note of notes) {
      if (note.end < timeOffset) continue;

      const x = (note.start - timeOffset) * PIXELS_PER_SECOND;
      const w = Math.max(2, (note.end - note.start) * PIXELS_PER_SECOND);
      const y = pitchToY(note.pitch, minPitch, maxPitch, CANVAS_HEIGHT) - noteHeight / 2;

      if (x + w < 0 || x > width) continue;

      // Note velocity -> opacity
      const alpha = 0.4 + (note.velocity / 127) * 0.6;

      ctx.fillStyle = noteColor;
      ctx.globalAlpha = alpha;
      ctx.fillRect(x, y, w, noteHeight);
      ctx.globalAlpha = 1.0;

      // Border
      ctx.strokeStyle = noteColor;
      ctx.lineWidth = 0.5;
      ctx.strokeRect(x, y, w, noteHeight);
    }

    // Playhead
    if (recording && notes.length > 0) {
      const playheadX = (maxTime - timeOffset) * PIXELS_PER_SECOND;
      ctx.strokeStyle = '#FFFFFF';
      ctx.lineWidth = 1.5;
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.moveTo(playheadX, 0);
      ctx.lineTo(playheadX, CANVAS_HEIGHT);
      ctx.stroke();
      ctx.setLineDash([]);
    }
  }, [notes, recording]);

  // Redraw when notes or recording state changes
  useEffect(() => {
    draw();
  }, [draw]);

  // Redraw on resize
  useEffect(() => {
    const handleResize = () => draw();
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, [draw]);

  return (
    <div ref={containerRef} className="w-full bg-slate-800 rounded-xl overflow-hidden">
      <canvas
        ref={canvasRef}
        style={{ width: '100%', height: `${CANVAS_HEIGHT}px`, display: 'block' }}
      />
    </div>
  );
}
