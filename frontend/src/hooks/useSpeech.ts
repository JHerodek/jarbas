import { useState, useCallback, useRef, useEffect } from 'react';
import { transcribeAudio, fetchSpeechHealth } from '../lib/api';
import { voz } from '../i18n/pt-BR/voz';
import { gravacaoParaWav } from '../lib/wav';
import { useBocaStore } from '../avatar/bocaStore';

export type SpeechState = 'idle' | 'recording' | 'transcribing';

/** Traduz o erro do getUserMedia no motivo que o usuário consegue resolver. */
export function motivoDoMicrofone(err: unknown): string {
  const nome = err instanceof DOMException || err instanceof Error ? err.name : '';
  if (nome === 'NotFoundError' || nome === 'OverconstrainedError') return voz.microfoneNaoEncontrado;
  if (nome === 'NotReadableError' || nome === 'AbortError') return voz.microfoneEmUso;
  if (nome === 'NotAllowedError' || nome === 'SecurityError') return voz.microfoneBloqueado;
  return voz.acessoMicrofoneNegado;
}

export function useSpeech() {
  const [state, setState] = useState<SpeechState>('idle');
  const [error, setError] = useState<string | null>(null);
  const [available, setAvailable] = useState(false);
  const [unavailableReason, setUnavailableReason] = useState<string | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const streamRef = useRef<MediaStream | null>(null);

  // Check if speech backend is available on mount
  useEffect(() => {
    fetchSpeechHealth()
      .then((health) => {
        setAvailable(health.available);
        setUnavailableReason(health.available ? null : (health.reason ?? null));
      })
      .catch(() => setAvailable(false));
  }, []);

  const startRecording = useCallback(async (): Promise<void> => {
    setError(null);

    if (!navigator.mediaDevices?.getUserMedia) {
      setError(voz.microfoneNaoSuportado);
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;

      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };

      recorder.start();
      mediaRecorderRef.current = recorder;
      setState('recording');
      useBocaStore.getState().definirOuvindo(true);
    } catch (err) {
      setError(motivoDoMicrofone(err));
      setState('idle');
    }
  }, []);

  const stopRecording = useCallback(async (): Promise<string> => {
    return new Promise((resolve, reject) => {
      const recorder = mediaRecorderRef.current;
      if (!recorder || recorder.state !== 'recording') {
        reject(new Error('Not recording'));
        return;
      }

      recorder.onstop = async () => {
        setState('transcribing');
        useBocaStore.getState().definirOuvindo(false);

        // Stop all audio tracks
        streamRef.current?.getTracks().forEach((track) => track.stop());
        streamRef.current = null;

        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' });
        chunksRef.current = [];

        try {
          const wav = await gravacaoParaWav(blob);
          const result = await transcribeAudio(wav, 'gravacao.wav');
          setState('idle');
          resolve(result.text);
        } catch (err) {
          setState('idle');
          const msg = err instanceof Error ? err.message : voz.falhaTranscricao;
          setError(msg);
          reject(err);
        }
      };

      recorder.stop();
    });
  }, []);

  return {
    state,
    error,
    available,
    unavailableReason,
    startRecording,
    stopRecording,
    isRecording: state === 'recording',
    isTranscribing: state === 'transcribing',
  };
}
