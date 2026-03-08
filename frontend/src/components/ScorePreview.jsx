import { useRef, useEffect, useState } from 'react';
import * as pdfjsLib from 'pdfjs-dist';

// Use the bundled worker
pdfjsLib.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.mjs',
  import.meta.url
).toString();

export default function ScorePreview({ arrangement }) {
  const canvasRef = useRef(null);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(0);
  const [pdfDoc, setPdfDoc] = useState(null);

  useEffect(() => {
    if (!arrangement?.score_pdf_path) return;

    const loadPdf = async () => {
      const doc = await pdfjsLib.getDocument(`/api/arrangements/${arrangement.id}/pdf`).promise;
      setPdfDoc(doc);
      setTotalPages(doc.numPages);
      setPage(1);
    };
    loadPdf().catch(console.error);
  }, [arrangement]);

  useEffect(() => {
    if (!pdfDoc || !canvasRef.current) return;

    const renderPage = async () => {
      const pg = await pdfDoc.getPage(page);
      const scale = 1.5;
      const viewport = pg.getViewport({ scale });
      const canvas = canvasRef.current;
      canvas.height = viewport.height;
      canvas.width = viewport.width;
      await pg.render({
        canvasContext: canvas.getContext('2d'),
        viewport,
      }).promise;
    };
    renderPage();
  }, [pdfDoc, page]);

  if (!arrangement) {
    return (
      <div className="flex items-center justify-center h-64 text-slate-500">
        Generate a score to preview it here
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold text-white">Score Preview</h2>
        <div className="flex gap-2">
          {arrangement.score_pdf_path && (
            <a
              href={`/api/arrangements/${arrangement.id}/pdf`}
              download
              className="px-4 py-2 rounded-lg bg-slate-700 hover:bg-slate-600 text-white text-sm transition"
            >
              Download PDF
            </a>
          )}
          {arrangement.score_musicxml_path && (
            <a
              href={`/api/arrangements/${arrangement.id}/musicxml`}
              download
              className="px-4 py-2 rounded-lg bg-slate-700 hover:bg-slate-600 text-white text-sm transition"
            >
              Download MusicXML
            </a>
          )}
        </div>
      </div>

      {arrangement.score_pdf_path ? (
        <div className="bg-white rounded-xl p-4 overflow-auto">
          <canvas ref={canvasRef} className="mx-auto" />
          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-4 mt-4">
              <button
                onClick={() => setPage(p => Math.max(1, p - 1))}
                disabled={page <= 1}
                className="px-3 py-1 rounded bg-slate-200 hover:bg-slate-300 text-slate-700 disabled:opacity-50"
              >
                Prev
              </button>
              <span className="text-slate-600 text-sm">
                Page {page} of {totalPages}
              </span>
              <button
                onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                disabled={page >= totalPages}
                className="px-3 py-1 rounded bg-slate-200 hover:bg-slate-300 text-slate-700 disabled:opacity-50"
              >
                Next
              </button>
            </div>
          )}
        </div>
      ) : (
        <div className="flex items-center justify-center h-64 bg-slate-800 rounded-xl text-slate-500">
          PDF not available. MusicXML may still be downloadable.
        </div>
      )}
    </div>
  );
}
