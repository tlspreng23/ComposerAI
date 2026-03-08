import { useRef, useEffect, useCallback } from 'react';
import WaveSurfer from 'wavesurfer.js';

export default function Waveform({ audioUrl, analyserNode, recording }) {
  const containerRef = useRef(null);
  const wavesurferRef = useRef(null);
  const canvasRef = useRef(null);
  const animFrameRef = useRef(null);

  // Static waveform for playback of recorded audio
  useEffect(() => {
    if (!containerRef.current || !audioUrl) return;

    const ws = WaveSurfer.create({
      container: containerRef.current,
      waveColor: '#64748b',
      progressColor: '#3b82f6',
      cursorColor: '#60a5fa',
      barWidth: 2,
      barGap: 1,
      barRadius: 2,
      height: 80,
      responsive: true,
      backend: 'WebAudio',
    });

    wavesurferRef.current = ws;
    ws.load(audioUrl);

    return () => ws.destroy();
  }, [audioUrl]);

  // Canvas ref callback to set size immediately when mounted
  const setCanvasRef = useCallback((node) => {
    canvasRef.current = node;
    if (node) {
      node.width = node.parentElement.clientWidth;
      node.height = 160;
    }
  }, []);

  // Live waveform visualization during recording
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !analyserNode || !recording) {
      if (animFrameRef.current) {
        cancelAnimationFrame(animFrameRef.current);
        animFrameRef.current = null;
      }
      return;
    }

    // Ensure canvas is sized
    canvas.width = canvas.parentElement.clientWidth;
    canvas.height = 160;

    const ctx = canvas.getContext('2d');
    const bufferLength = analyserNode.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);

    const draw = () => {
      animFrameRef.current = requestAnimationFrame(draw);
      analyserNode.getByteTimeDomainData(dataArray);

      const width = canvas.width;
      const height = canvas.height;

      ctx.fillStyle = '#1e293b';
      ctx.fillRect(0, 0, width, height);

      // Draw center line
      ctx.strokeStyle = '#334155';
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(0, height / 2);
      ctx.lineTo(width, height / 2);
      ctx.stroke();

      // Draw waveform with amplification for visibility
      ctx.lineWidth = 2;
      ctx.strokeStyle = '#3b82f6';
      ctx.beginPath();

      const sliceWidth = width / bufferLength;
      let x = 0;

      for (let i = 0; i < bufferLength; i++) {
        // Center around 0, amplify by 3x for visibility, then re-center
        const raw = (dataArray[i] - 128) / 128.0;
        const amplified = Math.max(-1, Math.min(1, raw * 3.0));
        const y = ((1 - amplified) * height) / 2;

        if (i === 0) {
          ctx.moveTo(x, y);
        } else {
          ctx.lineTo(x, y);
        }
        x += sliceWidth;
      }

      ctx.stroke();
    };

    draw();

    const handleResize = () => {
      canvas.width = canvas.parentElement.clientWidth;
      canvas.height = 160;
    };
    window.addEventListener('resize', handleResize);

    return () => {
      if (animFrameRef.current) {
        cancelAnimationFrame(animFrameRef.current);
        animFrameRef.current = null;
      }
      window.removeEventListener('resize', handleResize);
    };
  }, [analyserNode, recording]);

  const handlePlayPause = () => {
    wavesurferRef.current?.playPause();
  };

  const showLive = recording && analyserNode;

  return (
    <div className="bg-slate-800 rounded-xl p-4">
      {showLive ? (
        <canvas ref={setCanvasRef} className="w-full rounded" style={{ height: 160 }} />
      ) : (
        <>
          <div ref={containerRef} onClick={handlePlayPause} className="cursor-pointer" />
          {!audioUrl && (
            <div className="h-20 flex items-center justify-center text-slate-500 text-sm">
              Waveform will appear here during recording
            </div>
          )}
        </>
      )}
    </div>
  );
}
