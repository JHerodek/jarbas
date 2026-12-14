import { useEffect, useRef } from 'react';
import { gerarMalhaCabeca, deslocarBoca, clampBoca, piscar, type Malha } from './malha';
import { central } from '../i18n/pt-BR/central';
import { configuracaoDoEstado, type EstadoAvatar } from './estados';
import { projetar } from './projecao';

const FPS_MAXIMO = 30;
const MALHA: Malha = gerarMalhaCabeca();

interface Props {
  estado?: EstadoAvatar;
  /** Abertura da boca, de 0 a 1 (sincronizada com a fala). */
  mouthOpen?: number;
  /** Quando falso, a animação para (painel oculto). */
  ativo?: boolean;
  className?: string;
}

/** Cabeça wireframe em Canvas 2D: até 30 FPS, pausa fora de tela e respeita movimento reduzido. */
export function NeuralAvatar({ estado = 'repouso', mouthOpen = 0, ativo = true, className }: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const estadoRef = useRef(estado);
  const bocaRef = useRef(clampBoca(mouthOpen));
  estadoRef.current = estado;
  bocaRef.current = clampBoca(mouthOpen);

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext('2d');
    if (!canvas || !ctx || !ativo) return undefined;

    const reduzirMovimento =
      typeof window !== 'undefined' &&
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    let quadro = 0;
    let fase = 0;
    let anelFase = 0;
    const historico: number[] = [];
    let anterior = performance.now();
    let ultimoDesenho = 0;

    const desenhar = (agora: number) => {
      const dt = Math.min(0.1, (agora - anterior) / 1000);
      anterior = agora;
      const config = configuracaoDoEstado(estadoRef.current);
      fase += dt;
      anelFase += config.anel * dt;
      // Balanço suave de lado a lado: o rosto nunca vira de costas.
      const angulo = reduzirMovimento ? 0 : Math.sin(fase * config.rotacao * 1.5) * 0.28;

      const largura = canvas.clientWidth;
      const altura = canvas.clientHeight;
      if (canvas.width !== largura) canvas.width = largura;
      if (canvas.height !== altura) canvas.height = altura;

      const boca = bocaRef.current;
      const falando = estadoRef.current === 'falando' || boca > 0.05;
      // Piscar: fecha e abre em cerca de 180 ms a cada 4 s.
      const ciclo = fase % 4;
      const fechamento = reduzirMovimento || ciclo > 0.18 ? 0 : Math.sin((ciclo / 0.18) * Math.PI);
      const vertices = piscar(deslocarBoca(MALHA, boca), fechamento);
      const pontos = projetar(vertices, angulo, largura, altura);
      ctx.clearRect(0, 0, largura, altura);
      const brilho = config.brilho;
      const escala = Math.min(largura / 1.75, altura / 2.15);

      // HUD: anel tracejado, arcos girando e mira ao redor da cabeça.
      const cx = largura / 2;
      const cy = altura * 0.4;
      const raio = Math.min(largura, altura) * 0.46;
      ctx.lineWidth = 1;
      ctx.strokeStyle = `rgba(34, 211, 238, ${(0.18 * brilho).toFixed(3)})`;
      ctx.setLineDash([3, 6]);
      ctx.beginPath();
      ctx.arc(cx, cy, raio, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.lineWidth = 2;
      ctx.strokeStyle = `rgba(245, 158, 11, ${(0.45 * brilho).toFixed(3)})`;
      for (let k = 0; k < 3; k++) {
        const inicio = anelFase + (k * Math.PI * 2) / 3;
        ctx.beginPath();
        ctx.arc(cx, cy, raio * 1.06, inicio, inicio + 0.5);
        ctx.stroke();
      }
      ctx.lineWidth = 1;
      ctx.strokeStyle = `rgba(34, 211, 238, ${(0.15 * brilho).toFixed(3)})`;
      ctx.beginPath();
      ctx.moveTo(cx - raio * 1.12, cy);
      ctx.lineTo(cx - raio * 0.95, cy);
      ctx.moveTo(cx + raio * 0.95, cy);
      ctx.lineTo(cx + raio * 1.12, cy);
      ctx.stroke();

      // Cavidade da boca preenchida em âmbar conforme abre.
      if (boca > 0.04) {
        ctx.beginPath();
        MALHA.cavidadeBoca.forEach((i, k) => {
          const p = pontos[i];
          if (k === 0) ctx.moveTo(p.x, p.y);
          else ctx.lineTo(p.x, p.y);
        });
        ctx.closePath();
        ctx.fillStyle = `rgba(245, 158, 11, ${(0.15 + 0.45 * boca).toFixed(3)})`;
        ctx.fill();
      }

      // Arestas finas (duas passadas: halo e traço), depois as linhas fortes.
      const luz = falando ? 0.15 + 0.35 * boca : 0;
      ctx.lineWidth = 0.8;
      for (const [a, b] of MALHA.arestas) {
        const p = pontos[a];
        const q = pontos[b];
        const alfa = (0.22 + 0.5 * ((p.profundidade + q.profundidade) / 2)) * brilho;
        const ambar = MALHA.vertices[a].destaque && MALHA.vertices[b].destaque;
        ctx.strokeStyle = ambar
          ? `rgba(245, 158, 11, ${(alfa * 0.9).toFixed(3)})`
          : `rgba(34, 211, 238, ${alfa.toFixed(3)})`;
        ctx.beginPath();
        ctx.moveTo(p.x, p.y);
        ctx.lineTo(q.x, q.y);
        ctx.stroke();
      }
      ctx.lineWidth = 1.6;
      ctx.strokeStyle = `rgba(103, 232, 249, ${(0.55 + 0.4 * brilho).toFixed(3)})`;
      ctx.shadowColor = 'rgba(34, 211, 238, 0.8)';
      ctx.shadowBlur = 6;
      ctx.beginPath();
      for (const [a, b] of MALHA.contornos) {
        ctx.moveTo(pontos[a].x, pontos[a].y);
        ctx.lineTo(pontos[b].x, pontos[b].y);
      }
      ctx.stroke();
      ctx.shadowBlur = 0;

      // Nós âmbar (mais fortes enquanto fala) e íris.
      MALHA.vertices.forEach((v, i) => {
        if (!v.destaque) return;
        ctx.fillStyle = `rgba(245, 158, 11, ${Math.min(1, 0.8 + luz).toFixed(3)})`;
        ctx.fillRect(pontos[i].x - 1.5, pontos[i].y - 1.5, 3, 3);
      });
      for (const i of MALHA.iris) {
        ctx.fillStyle = 'rgba(245, 158, 11, 0.9)';
        ctx.beginPath();
        ctx.arc(pontos[i].x, pontos[i].y, Math.max(2, escala * 0.018), 0, Math.PI * 2);
        ctx.fill();
      }

      // Rótulo do estado e mini onda (a amplitude vem da fala real, nunca de números inventados).
      historico.push(boca);
      if (historico.length > 48) historico.shift();
      ctx.fillStyle = `rgba(34, 211, 238, ${(0.6 * brilho).toFixed(3)})`;
      ctx.font = '10px ui-monospace, monospace';
      ctx.textAlign = 'left';
      ctx.fillText(central.avatar.estados[estadoRef.current], 8, altura - 8);
      ctx.strokeStyle = 'rgba(245, 158, 11, 0.7)';
      ctx.lineWidth = 1;
      ctx.beginPath();
      historico.forEach((h, k) => {
        const x = 8 + k * 2;
        const y = altura - 22 - h * 14;
        if (k === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.stroke();
    };

    const passo = (agora: number) => {
      quadro = requestAnimationFrame(passo);
      if (agora - ultimoDesenho < 1000 / FPS_MAXIMO) return;
      ultimoDesenho = agora;
      desenhar(agora);
    };

    if (reduzirMovimento) {
      desenhar(performance.now());
      return undefined;
    }
    quadro = requestAnimationFrame(passo);
    return () => cancelAnimationFrame(quadro);
  }, [ativo]);

  return (
    <canvas
      ref={canvasRef}
      role="img"
      aria-label="Avatar do Alfred"
      className={className ?? 'h-full w-full'}
    />
  );
}
