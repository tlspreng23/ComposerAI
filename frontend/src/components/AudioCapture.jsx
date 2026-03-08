export default function AudioCapture({ recording, onStart, onStop, status }) {
  return (
    <div className="flex items-center gap-4">
      {!recording ? (
        <button
          onClick={onStart}
          className="px-6 py-3 rounded-full bg-red-600 hover:bg-red-700 text-white font-semibold flex items-center gap-2 transition shadow-lg"
        >
          <span className="w-3 h-3 rounded-full bg-white" />
          Start Recording
        </button>
      ) : (
        <button
          onClick={onStop}
          className="px-6 py-3 rounded-full bg-slate-600 hover:bg-slate-700 text-white font-semibold flex items-center gap-2 transition shadow-lg"
        >
          <span className="w-3 h-3 rounded-sm bg-white" />
          Stop Recording
        </button>
      )}
      <div className="flex items-center gap-2">
        <span
          className={`w-2 h-2 rounded-full ${
            recording ? 'bg-red-500 animate-pulse' : status === 'connected' ? 'bg-green-500' : 'bg-slate-500'
          }`}
        />
        <span className="text-sm text-slate-400 capitalize">{status}</span>
      </div>
    </div>
  );
}
