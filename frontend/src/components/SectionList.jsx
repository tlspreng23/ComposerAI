import { useState, useEffect } from 'react';
import TakeCard from './TakeCard';

export default function SectionList({ sections, fetchTakes, onSelectTake, results }) {
  const [expanded, setExpanded] = useState({});
  const [takes, setTakes] = useState({});

  const toggle = async (sectionId) => {
    setExpanded(prev => ({ ...prev, [sectionId]: !prev[sectionId] }));
    if (!takes[sectionId]) {
      const data = await fetchTakes(sectionId);
      setTakes(prev => ({ ...prev, [sectionId]: data }));
    }
  };

  // Refresh takes when new results arrive
  useEffect(() => {
    if (results.length === 0) return;
    const last = results[results.length - 1];
    if (last.section_id && takes[last.section_id]) {
      fetchTakes(last.section_id).then(data => {
        setTakes(prev => ({ ...prev, [last.section_id]: data }));
      });
    }
  }, [results, fetchTakes, takes]);

  return (
    <div className="space-y-2">
      <h3 className="text-sm font-semibold text-slate-400 uppercase tracking-wider mb-3">
        Sections
      </h3>
      {sections.length === 0 && (
        <p className="text-slate-500 text-sm">No sections yet. Start recording!</p>
      )}
      {sections.map(section => (
        <div key={section.id} className="bg-slate-800 rounded-xl overflow-hidden">
          <button
            onClick={() => toggle(section.id)}
            className="w-full px-4 py-3 flex items-center justify-between text-left hover:bg-slate-750 transition"
          >
            <div>
              <span className="font-medium text-white">{section.name}</span>
              <span className="ml-2 text-sm text-slate-400">
                {section.take_count} take{section.take_count !== 1 ? 's' : ''}
              </span>
            </div>
            <svg
              className={`w-4 h-4 text-slate-400 transform transition ${expanded[section.id] ? 'rotate-180' : ''}`}
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
            </svg>
          </button>
          {expanded[section.id] && takes[section.id] && (
            <div className="px-4 pb-3 space-y-2">
              {takes[section.id].map(take => (
                <TakeCard
                  key={take.id}
                  take={take}
                  onSelect={() => onSelectTake(take.id)}
                />
              ))}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
