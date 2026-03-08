import { useState, useEffect } from 'react';
import api from '../utils/api';

export default function ProjectSelector({ onSelect }) {
  const [projects, setProjects] = useState([]);
  const [name, setName] = useState('');
  const [instrument, setInstrument] = useState('piano');
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    api.get('/projects/').then(res => setProjects(res.data));
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!name.trim()) return;
    setCreating(true);
    const res = await api.post('/projects/', { name, instrument });
    setProjects(prev => [res.data, ...prev]);
    onSelect(res.data.id);
    setCreating(false);
  };

  return (
    <div className="min-h-screen flex items-center justify-center">
      <div className="bg-slate-800 rounded-2xl p-8 w-full max-w-md shadow-xl">
        <h1 className="text-3xl font-bold mb-6 text-white">ComposerAI</h1>

        <form onSubmit={handleCreate} className="mb-8">
          <h2 className="text-lg font-semibold mb-3 text-slate-300">New Project</h2>
          <input
            type="text"
            placeholder="Project name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full px-4 py-2 rounded-lg bg-slate-700 text-white border border-slate-600 focus:border-blue-500 focus:outline-none mb-3"
          />
          <select
            value={instrument}
            onChange={(e) => setInstrument(e.target.value)}
            className="w-full px-4 py-2 rounded-lg bg-slate-700 text-white border border-slate-600 focus:border-blue-500 focus:outline-none mb-4"
          >
            <option value="piano">Piano</option>
            <option value="guitar">Guitar</option>
            <option value="violin">Violin</option>
            <option value="voice">Voice</option>
          </select>
          <button
            type="submit"
            disabled={creating || !name.trim()}
            className="w-full py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-medium disabled:opacity-50 transition"
          >
            {creating ? 'Creating...' : 'Create Project'}
          </button>
        </form>

        {projects.length > 0 && (
          <div>
            <h2 className="text-lg font-semibold mb-3 text-slate-300">Recent Projects</h2>
            <div className="space-y-2">
              {projects.map(p => (
                <button
                  key={p.id}
                  onClick={() => onSelect(p.id)}
                  className="w-full text-left px-4 py-3 rounded-lg bg-slate-700 hover:bg-slate-600 transition text-white"
                >
                  <div className="font-medium">{p.name}</div>
                  <div className="text-sm text-slate-400">{p.instrument} &middot; {new Date(p.created_at).toLocaleDateString()}</div>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
