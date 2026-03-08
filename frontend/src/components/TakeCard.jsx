import { useRef, useState } from 'react';

export default function TakeCard({ take, onSelect }) {
  const audioRef = useRef(null);
  const [playing, setPlaying] = useState(false);

  const togglePlay = () => {
    if (!audioRef.current) return;
    if (playing) {
      audioRef.current.pause();
    } else {
      audioRef.current.play();
    }
    setPlaying(!playing);
  };

  const qualityColor = (score) => {
    if (score == null) return 'bg-slate-600 text-slate-300';
    if (score >= 0.7) return 'bg-green-900 text-green-300';
    if (score >= 0.4) return 'bg-yellow-900 text-yellow-300';
    return 'bg-red-900 text-red-300';
  };

  return (
    <div
      className={`flex items-center gap-3 px-3 py-2 rounded-lg ${
        take.is_selected ? 'bg-blue-900/30 border border-blue-700' : 'bg-slate-700/50'
      }`}
    >
      <button
        onClick={togglePlay}
        className="w-8 h-8 rounded-full bg-slate-600 hover:bg-slate-500 flex items-center justify-center shrink-0 transition"
      >
        {playing ? (
          <svg className="w-3 h-3 text-white" fill="currentColor" viewBox="0 0 24 24">
            <rect x="6" y="4" width="4" height="16" /><rect x="14" y="4" width="4" height="16" />
          </svg>
        ) : (
          <svg className="w-3 h-3 text-white ml-0.5" fill="currentColor" viewBox="0 0 24 24">
            <polygon points="5,3 19,12 5,21" />
          </svg>
        )}
      </button>

      <div className="flex-1 min-w-0">
        <span className="text-sm text-white">Take {take.take_number}</span>
        {take.duration_seconds && (
          <span className="text-xs text-slate-400 ml-2">
            {take.duration_seconds.toFixed(1)}s
          </span>
        )}
      </div>

      <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${qualityColor(take.quality_score)}`}>
        {take.quality_score != null ? `${(take.quality_score * 100).toFixed(0)}%` : '—'}
      </span>

      <input
        type="radio"
        checked={take.is_selected}
        onChange={onSelect}
        className="accent-blue-500"
        title="Select this take"
      />

      <audio
        ref={audioRef}
        src={`/api/takes/${take.id}/audio`}
        onEnded={() => setPlaying(false)}
        preload="none"
      />
    </div>
  );
}
