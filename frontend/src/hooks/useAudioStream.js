import { useState, useRef, useCallback, useEffect } from 'react';

export default function useAudioStream(projectId) {
  const [connected, setConnected] = useState(false);
  const [recording, setRecording] = useState(false);
  const [results, setResults] = useState([]);
  const [status, setStatus] = useState('idle');
  const [notes, setNotes] = useState([]);

  const wsRef = useRef(null);
  const streamRef = useRef(null);
  const workletRef = useRef(null);
  const audioCtxRef = useRef(null);
  const analyserRef = useRef(null);

  const connect = useCallback(() => {
    if (!projectId || wsRef.current) return;

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const ws = new WebSocket(`${protocol}//${window.location.host}/ws/audio/${projectId}`);

    ws.onopen = () => {
      setConnected(true);
      setStatus('connected');
    };

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.type === 'chunk_result') {
        setResults(prev => [...prev, data]);
        // Accumulate notes for piano roll
        if (data.notes && data.notes.length > 0) {
          setNotes(prev => [...prev, ...data.notes]);
        }
      }
      // section_started is informational — don't clear notes, keep accumulating
      setStatus(data.type === 'chunk_result' ? 'chunk processed' : data.type);
    };

    ws.onclose = () => {
      setConnected(false);
      setStatus('disconnected');
      wsRef.current = null;
    };

    ws.onerror = () => {
      setStatus('error');
    };

    wsRef.current = ws;
  }, [projectId]);

  const startRecording = useCallback(async () => {
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
      connect();
      // Wait for connection
      await new Promise(resolve => setTimeout(resolve, 500));
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          sampleRate: 44100,
          channelCount: 1,
          echoCancellation: false,
          noiseSuppression: false,
          autoGainControl: false,
        },
      });
      streamRef.current = stream;

      const audioCtx = new AudioContext({ sampleRate: 44100 });
      audioCtxRef.current = audioCtx;

      // Load the AudioWorklet processor inline via a blob
      const processorCode = `
        class AudioSender extends AudioWorkletProcessor {
          process(inputs) {
            const input = inputs[0];
            if (input.length > 0) {
              const samples = input[0];
              this.port.postMessage(samples.buffer);
            }
            return true;
          }
        }
        registerProcessor('audio-sender', AudioSender);
      `;
      const blob = new Blob([processorCode], { type: 'application/javascript' });
      const url = URL.createObjectURL(blob);
      await audioCtx.audioWorklet.addModule(url);
      URL.revokeObjectURL(url);

      const source = audioCtx.createMediaStreamSource(stream);
      const worklet = new AudioWorkletNode(audioCtx, 'audio-sender');
      workletRef.current = worklet;

      // Create analyser node for live waveform visualization
      const analyser = audioCtx.createAnalyser();
      analyser.fftSize = 2048;
      analyserRef.current = analyser;

      worklet.port.onmessage = (event) => {
        if (wsRef.current?.readyState === WebSocket.OPEN) {
          wsRef.current.send(event.data);
        }
      };

      source.connect(analyser);
      source.connect(worklet);
      worklet.connect(audioCtx.destination);

      setRecording(true);
      setNotes([]);
      setStatus('recording');
    } catch (err) {
      console.error('Failed to start recording:', err);
      setStatus('mic error');
    }
  }, [connect]);

  const stopRecording = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach(t => t.stop());
      streamRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close();
      audioCtxRef.current = null;
    }
    analyserRef.current = null;
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'stop' }));
    }
    setRecording(false);
    setStatus('stopped');
  }, []);

  const sendNextSection = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'next_section' }));
    }
  }, []);

  useEffect(() => {
    return () => {
      stopRecording();
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [stopRecording]);

  return {
    connected,
    recording,
    results,
    status,
    notes,
    connect,
    startRecording,
    stopRecording,
    sendNextSection,
    clearResults: () => setResults([]),
    clearNotes: () => setNotes([]),
    analyserRef,
  };
}
