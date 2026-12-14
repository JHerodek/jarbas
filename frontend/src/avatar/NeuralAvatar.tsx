import { useEffect, useRef } from 'react';
import { gerarMalhaCabeca, deslocarBoca, clampBoca, type Malha } from './malha';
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
    let angulo = 0;
    let anterior = performance.now();
    let ultimoDesenho = 0;

    const desenhar = (agora: number) => {
      const dt = (agora - anterior) / 1000;
      anterior = agora;
      const config = configuracaoDoEstado(estadoRef.current);
      if (!reduzirMovimento) angulo += config.rotacao * dt;

      const largura = canvas.clientWidth;
      const altura = canvas.clientHeight;
      if (canvas.width !== largura) canvas.width = largura;
      if (canvas.height !== altura) canvas.height = altura;

      const pontos = projetar(deslocarBoca(MALHA, bocaRef.current), angulo, largura, altura);
      ctx.clearRect(0, 0, largura, altura);
      ctx.lineWidth = 0.8;
      for (const [a, b] of MALHA.arestas) {
        const p = pontos[a];
        const q = pontos[b];
        const alfa = (0.25 + 0.6 * ((p.profundidade + q.profundidade) / 2)) * config.brilho;
        ctx.strokeStyle = `rgba(34, 211, 238, ${alfa.toFixed(3)})`;
        ctx.beginPath();
        ctx.moveTo(p.x, p.y);
        ctx.lineTo(q.x, q.y);
        ctx.stroke();
      }
      MALHA.vertices.forEach((v, i) => {
        if (!v.destaque) return;
        ctx.fillStyle = 'rgba(245, 158, 11, 0.95)';
        ctx.fillRect(pontos[i].x - 1.5, pontos[i].y - 1.5, 3, 3);
      });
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
