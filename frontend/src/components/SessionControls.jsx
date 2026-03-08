export default function SessionControls({
  onNextSection,
  lastResult,
}) {
  return (
    <div className="flex items-center gap-4 flex-wrap">
      <button
        onClick={onNextSection}
        className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-medium transition"
      >
        Next Section
      </button>

      {lastResult && (
        <div className="flex items-center gap-3 ml-auto text-sm">
          <span className="px-3 py-1 rounded-full bg-slate-700 text-slate-300">
            {lastResult.section_name} &middot; Take {lastResult.take_number}
          </span>
          {lastResult.quality_score != null && (
            <span
              className={`px-3 py-1 rounded-full font-medium ${
                lastResult.quality_score >= 0.7
                  ? 'bg-green-900 text-green-300'
                  : lastResult.quality_score >= 0.4
                  ? 'bg-yellow-900 text-yellow-300'
                  : 'bg-red-900 text-red-300'
              }`}
            >
              Q: {(lastResult.quality_score * 100).toFixed(0)}%
            </span>
          )}
          {lastResult.is_new_section && (
            <span className="px-3 py-1 rounded-full bg-blue-900 text-blue-300 font-medium">
              New Section
            </span>
          )}
        </div>
      )}
    </div>
  );
}
