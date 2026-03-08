export default function LoadingOverlay({ message = 'Arranging your composition...' }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/80 backdrop-blur-sm">
      <div className="flex flex-col items-center gap-4">
        <div className="w-12 h-12 border-4 border-slate-600 border-t-blue-500 rounded-full animate-spin" />
        <p className="text-lg font-medium text-white">{message}</p>
      </div>
    </div>
  );
}
