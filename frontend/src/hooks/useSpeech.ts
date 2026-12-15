import { useState, useCallback, useRef, useEffect } from 'react';
import { transcribeAudio, fetchSpeechHealth } from '../lib/api';
import { voz } from '../i18n/pt-BR/voz';
import { gravacaoParaWav } from '../lib/wav';
import { Gravador } from '../lib/gravador';
import { useBocaStore } from '../avatar/bocaStore';
import { relatarAoLog } from '../lib/diagnostico';

export type SpeechState = 'idle' | 'recording' | 'transcribing';

/** Traduz o erro do getUserMedia no motivo que o usuário consegue resolver. */
export function motivoDoMicrofone(err: unknown): string {
  const nome = err instanceof DOMException || err instanceof Error ? err.name : '';
  if (nome === 'NotFoundError' || nome === 'OverconstrainedError')
    return voz.microfoneNaoEncontrado;
  if (nome === 'NotReadableError' || nome === 'AbortError') return voz.microfoneEmUso;
  if (nome === 'NotAllowedError' || nome === 'SecurityError') return voz.microfoneBloqueado;
  return voz.acessoMicrofoneNegado;
}

export function useSpeech() {
  const [state, setState] = useState<SpeechState>('idle');
  const [error, setError] = useState<string | null>(null);
  const [available, setAvailable] = useState(false);
  const [unavailableReason, setUnavailableReason] = useState<string | null>(null);
  const gravadorRef = useRef<Gravador | null>(null);

  const gravador = useCallback((): Gravador => {
    if (gravadorRef.current === null) {
      gravadorRef.current = new Gravador(() => {
        useBocaStore.getState().definirOuvindo(false);
        relatarAoLog('microfone', 'O gravador falhou durante a gravação.');
        setError(voz.acessoMicrofoneNegado);
        setState('idle');
      });
    }
    return gravadorRef.current;
  }, []);

  // Ao sair da tela, para a gravação e solta o microfone.
  useEffect(() => {
    return () => {
      gravadorRef.current?.descartar();
      gravadorRef.current = null;
      useBocaStore.getState().definirOuvindo(false);
    };
  }, []);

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
      relatarAoLog('microfone', 'navigator.mediaDevices.getUserMedia não existe nesta janela.');
      setError(voz.microfoneNaoSuportado);
      return;
    }

    try {
      if (await gravador().iniciar()) {
        setState('recording');
        useBocaStore.getState().definirOuvindo(true);
      }
    } catch (err) {
      relatarAoLog('microfone', err);
      setError(motivoDoMicrofone(err));
      setState('idle');
    }
  }, [gravador]);

  const stopRecording = useCallback(async (): Promise<string> => {
    const atual = gravadorRef.current;
    if (!atual) throw new Error('Not recording');
    const blob = await atual.parar();
    setState('transcribing');
    useBocaStore.getState().definirOuvindo(false);
    try {
      const wav = await gravacaoParaWav(blob);
      const result = await transcribeAudio(wav, 'gravacao.wav');
      setState('idle');
      return result.text;
    } catch (err) {
      relatarAoLog('escuta', err);
      setState('idle');
      setError(err instanceof Error ? err.message : voz.falhaTranscricao);
      throw err;
    }
  }, []);

  const limparErro = useCallback(() => setError(null), []);

  return {
    state,
    error,
    limparErro,
    available,
    unavailableReason,
    startRecording,
    stopRecording,
    isRecording: state === 'recording',
    isTranscribing: state === 'transcribing',
  };
}
