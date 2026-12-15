import { useEffect } from 'react';
import { useNavigate } from 'react-router';
import { chamarPeloNome, transcribeAudio } from '../lib/api';
import { EscutaPorNome } from '../lib/escutaPorNome';
import { useEscutaStore } from '../lib/escutaStore';
import { tratarTrecho } from '../lib/fluxoEscuta';
import { useTtsStore } from '../lib/tts';
import { useBocaStore } from '../avatar/bocaStore';
import { relatarAoLog } from '../lib/diagnostico';
import { voz } from '../i18n/pt-BR/voz';

const ESPERA_DO_COMANDO_MS = 8000;

/** Sinal curto de que o Alfred ouviu o nome. Sem Web Audio, fica mudo. */
function sinal(): void {
  if (typeof AudioContext === 'undefined') return;
  try {
    const ctx = new AudioContext();
    const osc = ctx.createOscillator();
    const ganho = ctx.createGain();
    ganho.gain.value = 0.05;
    osc.frequency.value = 880;
    osc.connect(ganho);
    ganho.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.12);
    osc.onended = () => void ctx.close();
  } catch {
    // sem som: o indicador visual basta
  }
}

/**
 * Escuta contínua pelo nome "Alfred" (FU-T27). Roda no Layout, então vale em qualquer tela.
 * Só abre o microfone se o usuário ligou o interruptor. O comando ouvido vai para o chat
 * como mensagem de voz comum: mesma lista fechada de ferramentas e mesmas confirmações.
 */
export function useEscutaPorNome(): void {
  const ligada = useEscutaStore((s) => s.ligada);
  const navigate = useNavigate();

  useEffect(() => {
    if (!ligada) return undefined;
    const { definirEstado, entregarComando } = useEscutaStore.getState();
    let aguardando = false;
    let ocupado = false;
    let prazo: ReturnType<typeof setTimeout> | null = null;

    const limparPrazo = () => {
      if (prazo) clearTimeout(prazo);
      prazo = null;
    };

    const escuta = new EscutaPorNome((wav) => {
      if (ocupado) return;
      ocupado = true;
      limparPrazo();
      void tratarTrecho(wav, aguardando, {
        chamarPeloNome,
        transcrever: async (w) => (await transcribeAudio(w, 'comando.wav')).text,
        entregar: (texto) => {
          entregarComando(texto);
          navigate('/');
        },
        mudarEstado: (estado) => {
          definirEstado(estado);
          useBocaStore.getState().definirOuvindo(estado === 'chamado');
        },
      })
        .then((agora) => {
          if (agora && !aguardando) sinal();
          aguardando = agora;
          if (agora) {
            prazo = setTimeout(() => {
              aguardando = false;
              definirEstado('ouvindo');
              useBocaStore.getState().definirOuvindo(false);
            }, ESPERA_DO_COMANDO_MS);
          }
        })
        .finally(() => {
          ocupado = false;
        });
    });

    // Pausa enquanto o Alfred fala.
    const aoMudarFala = (estado: string) => escuta.pausar(estado !== 'idle');
    const cancelar = useTtsStore.subscribe((s) => aoMudarFala(s.state));
    aoMudarFala(useTtsStore.getState().state);

    escuta.iniciar().then(
      () => definirEstado('ouvindo'),
      (erro: unknown) => {
        relatarAoLog('escuta', erro);
        definirEstado('erro', voz.escuta.semMicrofone);
      },
    );

    return () => {
      limparPrazo();
      cancelar();
      escuta.parar();
      useBocaStore.getState().definirOuvindo(false);
    };
  }, [ligada, navigate]);
}
