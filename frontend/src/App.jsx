import { useState } from 'react';
import ProjectSelector from './components/ProjectSelector';
import AudioCapture from './components/AudioCapture';
import Waveform from './components/Waveform';
import SessionControls from './components/SessionControls';
import PianoRoll from './components/PianoRoll';
import SectionList from './components/SectionList';
import ArrangementView from './components/ArrangementView';
import ScorePreview from './components/ScorePreview';
import LoadingOverlay from './components/LoadingOverlay';
import useAudioStream from './hooks/useAudioStream';
import useProject from './hooks/useProject';

function App() {
  const [projectId, setProjectId] = useState(null);
  const [view, setView] = useState('session'); // session | arrange | score
  const [arranging, setArranging] = useState(false);

  const {
    project,
    sections,
    arrangements,
    refresh,
    fetchSections,
    fetchTakes,
    selectTake,
    createArrangement,
    generateScore,
    autoArrange,
  } = useProject(projectId);

  const {
    recording,
    results,
    status,
    notes,
    connect,
    startRecording,
    stopRecording,
    sendNextSection,
    analyserRef,
  } = useAudioStream(projectId);

  const lastResult = results.length > 0 ? results[results.length - 1] : null;

  if (!projectId) {
    return <ProjectSelector onSelect={(id) => { setProjectId(id); }} />;
  }

  const handleStart = () => {
    connect();
    startRecording();
  };

  const handleStop = async () => {
    stopRecording();
    // Wait for final chunk to process, then auto-arrange
    setArranging(true);
    try {
      await new Promise(resolve => setTimeout(resolve, 2000));
      await autoArrange();
      setView('arrange');
    } catch (err) {
      console.error('Auto-arrangement failed:', err);
      await fetchSections();
    } finally {
      setArranging(false);
    }
  };

  const handleGenerateScore = async (arrangementId, instrument, grid) => {
    const result = await generateScore(arrangementId, instrument, grid);
    await refresh();
    setView('score');
    return result;
  };

  const currentArrangement = arrangements.find(a => a.is_current);

  return (
    <div className="min-h-screen bg-slate-900">
      {arranging && <LoadingOverlay message="Arranging your composition..." />}
      {/* Header */}
      <header className="border-b border-slate-700 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-4">
          <button
            onClick={() => setProjectId(null)}
            className="text-slate-400 hover:text-white transition"
          >
            &larr;
          </button>
          <h1 className="text-xl font-bold text-white">
            {project?.name || 'Loading...'}
          </h1>
          <span className="text-sm text-slate-400">
            {project?.instrument} &middot; {project?.tempo_bpm} BPM &middot; {project?.key_signature}
          </span>
        </div>
        <nav className="flex gap-1">
          {['session', 'arrange', 'score'].map(v => (
            <button
              key={v}
              onClick={() => { setView(v); if (v !== 'session') fetchSections(); }}
              className={`px-4 py-2 rounded-lg text-sm font-medium transition ${
                view === v
                  ? 'bg-blue-600 text-white'
                  : 'text-slate-400 hover:text-white hover:bg-slate-800'
              }`}
            >
              {v === 'session' ? 'Live Session' : v === 'arrange' ? 'Arrange' : 'Score'}
            </button>
          ))}
        </nav>
      </header>

      {/* Main Content */}
      <main className="p-6">
        {view === 'session' && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 space-y-4">
              <Waveform audioUrl={null} analyserNode={analyserRef.current} recording={recording} />
              <PianoRoll notes={notes} recording={recording} />
              <AudioCapture
                recording={recording}
                onStart={handleStart}
                onStop={handleStop}
                status={status}
              />
              <SessionControls
                onNextSection={sendNextSection}
                lastResult={lastResult}
              />

              {/* Results log */}
              {results.length > 0 && (
                <div className="bg-slate-800 rounded-xl p-4 max-h-64 overflow-y-auto">
                  <h3 className="text-sm font-semibold text-slate-400 mb-2">Session Log</h3>
                  <div className="space-y-1">
                    {results.map((r, i) => (
                      <div key={i} className="text-sm text-slate-300 flex items-center gap-2">
                        <span className="text-slate-500">#{i + 1}</span>
                        <span>{r.section_name} Take {r.take_number}</span>
                        <span className="text-xs text-slate-500">{r.duration_seconds}s</span>
                        {r.is_new_section && (
                          <span className="text-xs text-blue-400">new section</span>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <div className="lg:col-span-1">
              <SectionList
                sections={sections}
                fetchTakes={fetchTakes}
                onSelectTake={selectTake}
                results={results}
              />
            </div>
          </div>
        )}

        {view === 'arrange' && (
          <ArrangementView
            sections={sections}
            fetchTakes={fetchTakes}
            onSelectTake={selectTake}
            onCreateArrangement={createArrangement}
            onGenerateScore={handleGenerateScore}
            arrangements={arrangements}
          />
        )}

        {view === 'score' && (
          <ScorePreview arrangement={currentArrangement} />
        )}
      </main>
    </div>
  );
}

export default App;
