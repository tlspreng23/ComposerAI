import { useRef, useState, useEffect, useCallback } from 'react';
import api from '../utils/api';

const MIDI_LOW = 21;
const MIDI_HIGH = 108;
const NUM_KEYS = MIDI_HIGH - MIDI_LOW + 1;
const KEY_HEIGHT = 6;
const PIXELS_PER_SECOND = 120;
const CANVAS_HEIGHT = NUM_KEYS * KEY_HEIGHT;

function isBlackKey(midi) {
  const note = midi % 12;
  return [1, 3, 6, 8, 10].includes(note);
}

export default function NoteEditor({ arrangementId, onSave }) {
  const canvasRef = useRef(null);
  const containerRef = useRef(null);
  const [notes, setNotes] = useState([]);
  const [selected, setSelected] = useState(new Set());
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [history, setHistory] = useState([]);
  const [dragging, setDragging] = useState(null);
  const [dragStart, setDragStart] = useState(null);

  // Load notes from backend
  useEffect(() => {
    if (!arrangementId) return;
    setLoading(true);
    api.get(`/arrangements/${arrangementId}/notes`)
      .then(res => {
        setNotes(res.data.notes || []);
        setSelected(new Set());
        setHistory([]);
      })
      .catch(err => console.error('Failed to load notes:', err))
      .finally(() => setLoading(false));
  }, [arrangementId]);

  const pushHistory = useCallback(() => {
    setHistory(prev => [...prev, JSON.parse(JSON.stringify(notes))]);
  }, [notes]);

  const undo = useCallback(() => {
    if (history.length === 0) return;
    const prev = history[history.length - 1];
    setNotes(prev);
    setHistory(h => h.slice(0, -1));
  }, [history]);

  const deleteSelected = useCallback(() => {
    if (selected.size === 0) return;
    pushHistory();
    setNotes(prev => prev.filter((_, i) => !selected.has(i)));
    setSelected(new Set());
  }, [selected, pushHistory]);

  // Keyboard shortcuts
  useEffect(() => {
    const handleKey = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'z') {
        e.preventDefault();
        undo();
      } else if (e.key === 'Delete' || e.key === 'Backspace') {
        e.preventDefault();
        deleteSelected();
      }
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [undo, deleteSelected]);

  // Calculate canvas width based on note range
  const maxTime = notes.length > 0 ? Math.max(...notes.map(n => n.end)) + 2 : 10;
  const canvasWidth = Math.max(800, maxTime * PIXELS_PER_SECOND);

  // Draw canvas
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    canvas.width = canvasWidth;
    canvas.height = CANVAS_HEIGHT;

    // Background
    ctx.fillStyle = '#1E293B';
    ctx.fillRect(0, 0, canvasWidth, CANVAS_HEIGHT);

    // Piano key guides
    for (let i = 0; i < NUM_KEYS; i++) {
      const midi = MIDI_HIGH - i;
      const y = i * KEY_HEIGHT;
      if (isBlackKey(midi)) {
        ctx.fillStyle = '#0F172A';
        ctx.fillRect(0, y, canvasWidth, KEY_HEIGHT);
      }
      if (midi % 12 === 0) {
        ctx.strokeStyle = '#334155';
        ctx.lineWidth = 0.5;
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(canvasWidth, y);
        ctx.stroke();
      }
    }

    // Time grid (every second)
    for (let t = 0; t < maxTime; t++) {
      const x = t * PIXELS_PER_SECOND;
      ctx.strokeStyle = '#334155';
      ctx.lineWidth = t % 4 === 0 ? 1 : 0.3;
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, CANVAS_HEIGHT);
      ctx.stroke();
    }

    // Draw notes
    notes.forEach((note, i) => {
      const x = note.start * PIXELS_PER_SECOND;
      const w = Math.max(3, (note.end - note.start) * PIXELS_PER_SECOND);
      const y = (MIDI_HIGH - note.pitch) * KEY_HEIGHT;

      const isSelected = selected.has(i);
      ctx.fillStyle = isSelected ? '#FACC15' : '#3B82F6';
      ctx.globalAlpha = 0.5 + (note.velocity / 127) * 0.5;
      ctx.fillRect(x, y, w, KEY_HEIGHT - 1);
      ctx.globalAlpha = 1.0;

      if (isSelected) {
        ctx.strokeStyle = '#FACC15';
        ctx.lineWidth = 1.5;
        ctx.strokeRect(x, y, w, KEY_HEIGHT - 1);
      }
    });
  }, [notes, selected, canvasWidth, maxTime]);

  // Mouse handlers for selection and dragging
  const getNoteAt = (canvasX, canvasY) => {
    for (let i = notes.length - 1; i >= 0; i--) {
      const note = notes[i];
      const nx = note.start * PIXELS_PER_SECOND;
      const nw = Math.max(3, (note.end - note.start) * PIXELS_PER_SECOND);
      const ny = (MIDI_HIGH - note.pitch) * KEY_HEIGHT;
      if (canvasX >= nx && canvasX <= nx + nw && canvasY >= ny && canvasY <= ny + KEY_HEIGHT) {
        return i;
      }
    }
    return -1;
  };

  const getCanvasCoords = (e) => {
    const canvas = canvasRef.current;
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;
    return {
      x: (e.clientX - rect.left) * scaleX,
      y: (e.clientY - rect.top) * scaleY,
    };
  };

  const handleMouseDown = (e) => {
    const { x, y } = getCanvasCoords(e);
    const idx = getNoteAt(x, y);

    if (idx >= 0) {
      if (e.shiftKey) {
        // Toggle selection
        setSelected(prev => {
          const next = new Set(prev);
          if (next.has(idx)) next.delete(idx); else next.add(idx);
          return next;
        });
      } else if (!selected.has(idx)) {
        setSelected(new Set([idx]));
      }
      setDragging(idx);
      setDragStart({ x, y, note: { ...notes[idx] } });
    } else {
      if (!e.shiftKey) setSelected(new Set());
    }
  };

  const handleMouseMove = (e) => {
    if (dragging === null || !dragStart) return;

    const { x, y } = getCanvasCoords(e);
    const dx = x - dragStart.x;
    const dy = y - dragStart.y;

    const timeDelta = dx / PIXELS_PER_SECOND;
    const pitchDelta = -Math.round(dy / KEY_HEIGHT);

    setNotes(prev => {
      const next = [...prev];
      for (const idx of selected) {
        if (idx === dragging) {
          const orig = dragStart.note;
          const duration = orig.end - orig.start;
          next[idx] = {
            ...next[idx],
            start: Math.max(0, orig.start + timeDelta),
            end: Math.max(0, orig.start + timeDelta + duration),
            pitch: Math.min(MIDI_HIGH, Math.max(MIDI_LOW, orig.pitch + pitchDelta)),
          };
        }
      }
      return next;
    });
  };

  const handleMouseUp = () => {
    if (dragging !== null) {
      pushHistory();
    }
    setDragging(null);
    setDragStart(null);
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await api.put(`/arrangements/${arrangementId}/notes`, notes);
      if (onSave) onSave();
    } catch (err) {
      console.error('Failed to save notes:', err);
    }
    setSaving(false);
  };

  if (loading) {
    return (
      <div className="bg-slate-800 rounded-xl p-8 text-center text-slate-400">
        Loading notes...
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-sm text-slate-400">
            {notes.length} notes &middot; {selected.size} selected
          </span>
          <button
            onClick={undo}
            disabled={history.length === 0}
            className="px-3 py-1 text-xs rounded bg-slate-700 text-slate-300 hover:bg-slate-600 disabled:opacity-30 transition"
          >
            Undo (Cmd+Z)
          </button>
          <button
            onClick={deleteSelected}
            disabled={selected.size === 0}
            className="px-3 py-1 text-xs rounded bg-red-900 text-red-300 hover:bg-red-800 disabled:opacity-30 transition"
          >
            Delete
          </button>
        </div>
        <button
          onClick={handleSave}
          disabled={saving}
          className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-medium disabled:opacity-50 transition"
        >
          {saving ? 'Saving...' : 'Save Changes'}
        </button>
      </div>

      <div
        ref={containerRef}
        className="w-full bg-slate-800 rounded-xl overflow-x-auto overflow-y-hidden"
      >
        <canvas
          ref={canvasRef}
          className="cursor-crosshair"
          style={{ height: `${CANVAS_HEIGHT}px`, width: `${canvasWidth}px` }}
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUp}
          onMouseLeave={handleMouseUp}
        />
      </div>

      <p className="text-xs text-slate-500">
        Click to select &middot; Shift+click for multi-select &middot; Drag to move &middot; Delete/Backspace to remove &middot; Cmd+Z to undo
      </p>
    </div>
  );
}
