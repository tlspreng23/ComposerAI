import { useState, useEffect } from 'react';
import {
  DndContext,
  closestCenter,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
} from '@dnd-kit/core';
import {
  arrayMove,
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from '@dnd-kit/sortable';
import { CSS } from '@dnd-kit/utilities';
import TakeCard from './TakeCard';
import NoteEditor from './NoteEditor';
import api from '../utils/api';

function SortableSection({ section, takes, expanded, onToggle, onSelectTake }) {
  const { attributes, listeners, setNodeRef, transform, transition } = useSortable({
    id: section.id,
  });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
  };

  return (
    <div ref={setNodeRef} style={style} className="bg-slate-800 rounded-xl overflow-hidden">
      <div className="flex items-center">
        <button
          {...attributes}
          {...listeners}
          className="px-3 py-4 cursor-grab text-slate-500 hover:text-slate-300"
        >
          <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 24 24">
            <circle cx="9" cy="6" r="1.5" /><circle cx="15" cy="6" r="1.5" />
            <circle cx="9" cy="12" r="1.5" /><circle cx="15" cy="12" r="1.5" />
            <circle cx="9" cy="18" r="1.5" /><circle cx="15" cy="18" r="1.5" />
          </svg>
        </button>
        <button
          onClick={() => onToggle(section.id)}
          className="flex-1 px-2 py-3 flex items-center justify-between text-left hover:bg-slate-750 transition"
        >
          <span className="font-medium text-white">{section.name}</span>
          <svg
            className={`w-4 h-4 text-slate-400 transform transition ${expanded ? 'rotate-180' : ''}`}
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
          >
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
          </svg>
        </button>
      </div>
      {expanded && takes && (
        <div className="px-4 pb-3 space-y-2">
          {takes.map(take => (
            <TakeCard key={take.id} take={take} onSelect={() => onSelectTake(take.id)} />
          ))}
        </div>
      )}
    </div>
  );
}

export default function ArrangementView({
  sections: initialSections,
  fetchTakes,
  onSelectTake,
  onCreateArrangement,
  onGenerateScore,
  arrangements,
}) {
  const [sections, setSections] = useState(initialSections);
  const [expanded, setExpanded] = useState({});
  const [takes, setTakes] = useState({});
  const [generating, setGenerating] = useState(false);
  const [editingNotes, setEditingNotes] = useState(false);

  useEffect(() => {
    setSections(initialSections);
  }, [initialSections]);

  const sensors = useSensors(
    useSensor(PointerSensor),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates })
  );

  const toggle = async (id) => {
    setExpanded(prev => ({ ...prev, [id]: !prev[id] }));
    if (!takes[id]) {
      const data = await fetchTakes(id);
      setTakes(prev => ({ ...prev, [id]: data }));
    }
  };

  const handleDragEnd = async (event) => {
    const { active, over } = event;
    if (!over || active.id === over.id) return;

    const oldIndex = sections.findIndex(s => s.id === active.id);
    const newIndex = sections.findIndex(s => s.id === over.id);
    const reordered = arrayMove(sections, oldIndex, newIndex);
    setSections(reordered);

    // Persist reorder to backend
    if (sections.length > 0) {
      const projectId = sections[0].project_id;
      const items = reordered.map((s, i) => ({
        section_id: s.id,
        order_index: i,
      }));
      try {
        await api.put(`/sections/${projectId}/reorder`, items);
      } catch (err) {
        console.error('Failed to save reorder:', err);
      }
    }
  };

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const sectionOrder = sections.map(s => ({ section_id: s.id }));
      const arr = await onCreateArrangement('Arrangement', sectionOrder);
      await onGenerateScore(arr.id, 'piano', '16th');
    } catch (err) {
      console.error('Score generation failed:', err);
    }
    setGenerating(false);
  };

  const currentArrangement = arrangements?.find(a => a.is_current);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold text-white">Arrangement</h2>
        <div className="flex items-center gap-2">
          {currentArrangement && (
            <button
              onClick={() => setEditingNotes(!editingNotes)}
              className={`px-4 py-2 rounded-lg text-sm font-medium transition ${
                editingNotes
                  ? 'bg-amber-600 hover:bg-amber-700 text-white'
                  : 'bg-slate-700 hover:bg-slate-600 text-slate-300'
              }`}
            >
              {editingNotes ? 'Close Editor' : 'Edit Notes'}
            </button>
          )}
          <button
            onClick={handleGenerate}
            disabled={generating || sections.length === 0}
            className="px-5 py-2 rounded-lg bg-purple-600 hover:bg-purple-700 text-white font-medium disabled:opacity-50 transition"
          >
            {generating ? 'Generating...' : 'Generate Score'}
          </button>
        </div>
      </div>

      <p className="text-sm text-slate-400">Drag sections to reorder. Select the best take for each.</p>

      <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
        <SortableContext items={sections.map(s => s.id)} strategy={verticalListSortingStrategy}>
          <div className="space-y-2">
            {sections.map(section => (
              <SortableSection
                key={section.id}
                section={section}
                takes={takes[section.id]}
                expanded={expanded[section.id]}
                onToggle={toggle}
                onSelectTake={onSelectTake}
              />
            ))}
          </div>
        </SortableContext>
      </DndContext>

      {editingNotes && currentArrangement && (
        <div className="mt-6">
          <h3 className="text-lg font-semibold text-white mb-3">Note Editor</h3>
          <NoteEditor
            arrangementId={currentArrangement.id}
            onSave={() => {
              // Regenerate score after saving
              handleGenerate();
            }}
          />
        </div>
      )}
    </div>
  );
}
