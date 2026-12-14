import { useEffect, useRef } from 'react';
import { gerarMalhaCabeca, deslocarBoca, clampBoca, piscar, type Malha } from './malha';
import { central } from '../i18n/pt-BR/central';
import { configuracaoDoEstado, type EstadoAvatar } from './estados';
import { projetar } from './projecao';

const FPS_MAXIMO = 30;
const MALHA: Malha = gerarMalhaCabeca();
/** Índices dos botões da camisa (vértices do eixo do peito). */
const BOTOES = MALHA.botoes;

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
    let ultimaAmplitude = -10;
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
      // O rosto sempre olha de frente: sem giro nem balanço.
      const angulo = 0;

      const largura = canvas.clientWidth;
      const altura = canvas.clientHeight;
      if (canvas.width !== largura) canvas.width = largura;
      if (canvas.height !== altura) canvas.height = altura;

      // Amplitude real da fala. Se o áudio não entregar amplitude (analisador indisponível),
      // enquanto o estado é "falando" a boca se mexe por conta própria, para sempre abrir ao falar.
      const real = bocaRef.current;
      if (real > 0.03) ultimaAmplitude = fase;
      const semAmplitude = fase - ultimaAmplitude > 0.5;
      const sintetica =
        estadoRef.current === 'falando' && semAmplitude && !reduzirMovimento
          ? 0.2 + 0.4 * Math.abs(Math.sin(fase * 9)) * Math.abs(Math.sin(fase * 4.3 + 1))
          : 0;
      const boca = Math.max(real, sintetica);
      const falando = estadoRef.current === 'falando' || boca > 0.05;
      // Piscar: fecha e abre em cerca de 180 ms a cada 4 s.
      const ciclo = fase % 4;
      const fechamento = reduzirMovimento || ciclo > 0.18 ? 0 : Math.sin((ciclo / 0.18) * Math.PI);
      const vertices = piscar(deslocarBoca(MALHA, boca), fechamento);
      const pontos = projetar(vertices, angulo, largura, altura);
      ctx.clearRect(0, 0, largura, altura);
      const brilho = config.brilho;
      const escala = Math.min(largura / 1.6, altura / 2.45);

      const cx0 = largura / 2;
      const cy0 = altura * 0.38;
      // Névoa de luz atrás da cabeça, como na referência.
      const luzFundo = ctx.createRadialGradient(cx0, cy0, 0, cx0, cy0, Math.min(largura, altura) * 0.7);
      luzFundo.addColorStop(0, `rgba(34, 211, 238, ${(0.16 * brilho + 0.1 * boca).toFixed(3)})`);
      luzFundo.addColorStop(1, 'rgba(34, 211, 238, 0)');
      ctx.fillStyle = luzFundo;
      ctx.fillRect(0, 0, largura, altura);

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
      // Arcos largos e foscos nas laterais, como o anel da referência.
      ctx.lineWidth = 5;
      ctx.strokeStyle = 'rgba(110, 170, 190, 0.28)';
      for (const [ini, fim] of [[Math.PI * 0.78, Math.PI * 1.22], [-Math.PI * 0.22, Math.PI * 0.22]]) {
        ctx.beginPath();
        ctx.arc(cx, cy, raio * 1.1, ini + Math.sin(anelFase * 0.3) * 0.08, fim + Math.sin(anelFase * 0.3) * 0.08);
        ctx.stroke();
      }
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

      // Arestas finas das facetas, em dois lotes (ciano e âmbar), com brilho suave.
      const luz = falando ? 0.15 + 0.35 * boca : 0;
      ctx.lineWidth = 0.9;
      ctx.shadowBlur = 4;
      for (const ambar of [false, true]) {
        ctx.strokeStyle = ambar
          ? `rgba(251, 191, 36, ${Math.min(1, 0.7 * brilho + luz).toFixed(3)})`
          : `rgba(125, 235, 250, ${(0.55 * brilho + 0.1).toFixed(3)})`;
        ctx.shadowColor = ambar ? 'rgba(251, 191, 36, 0.7)' : 'rgba(34, 211, 238, 0.7)';
        ctx.beginPath();
        for (const [a, b] of MALHA.arestas) {
          const doisAmbar = MALHA.vertices[a].destaque && MALHA.vertices[b].destaque;
          if (doisAmbar !== ambar) continue;
          ctx.moveTo(pontos[a].x, pontos[a].y);
          ctx.lineTo(pontos[b].x, pontos[b].y);
        }
        ctx.stroke();
      }

      // Traços: curvas suaves (quadráticas pelos pontos médios), mais firmes que as facetas.
      const curva = (ids: number[], fechado: boolean, angular: boolean) => {
        const pts = ids.map((k) => pontos[k]);
        const n = pts.length;
        if (n < 2) return;
        if (angular) {
          ctx.moveTo(pts[0].x, pts[0].y);
          for (let k = 1; k < n; k++) ctx.lineTo(pts[k].x, pts[k].y);
          if (fechado) ctx.closePath();
          return;
        }
        const meio = (u: { x: number; y: number }, v: { x: number; y: number }) => ({
          x: (u.x + v.x) / 2,
          y: (u.y + v.y) / 2,
        });
        if (fechado) {
          const m0 = meio(pts[n - 1], pts[0]);
          ctx.moveTo(m0.x, m0.y);
          for (let k = 0; k < n; k++) {
            const m = meio(pts[k], pts[(k + 1) % n]);
            ctx.quadraticCurveTo(pts[k].x, pts[k].y, m.x, m.y);
          }
        } else {
          ctx.moveTo(pts[0].x, pts[0].y);
          for (let k = 1; k < n - 1; k++) {
            const m = meio(pts[k], pts[k + 1]);
            ctx.quadraticCurveTo(pts[k].x, pts[k].y, m.x, m.y);
          }
          ctx.lineTo(pts[n - 1].x, pts[n - 1].y);
        }
      };
      ctx.lineJoin = 'round';
      ctx.lineCap = 'round';
      ctx.shadowBlur = 14;
      for (const t of MALHA.tracos) {
        ctx.lineWidth = t.fino ? 0.9 : 1.5;
        const cor = t.ambar ? '253, 211, 77' : '165, 243, 252';
        ctx.strokeStyle = `rgba(${cor}, ${(t.fino ? 0.45 : 0.75 + 0.2 * brilho).toFixed(3)})`;
        ctx.shadowColor = t.ambar ? 'rgba(251, 191, 36, 0.8)' : 'rgba(34, 211, 238, 0.9)';
        ctx.beginPath();
        curva(t.ids, t.fechado, t.angular);
        ctx.stroke();
      }

      // Nós brilhantes em todos os vértices: ciano nos comuns, âmbar nos destacados.
      const raioNo = Math.max(1.3, escala * 0.0085);
      MALHA.vertices.forEach((v, i) => {
        const p = pontos[i];
        ctx.shadowBlur = 10;
        if (v.destaque) {
          ctx.shadowColor = 'rgba(251, 191, 36, 0.95)';
          ctx.fillStyle = `rgba(253, 224, 71, ${Math.min(1, 0.85 + luz).toFixed(3)})`;
        } else {
          ctx.shadowColor = 'rgba(34, 211, 238, 0.9)';
          ctx.fillStyle = 'rgba(207, 250, 254, 0.9)';
        }
        ctx.beginPath();
        ctx.arc(p.x, p.y, v.destaque ? raioNo * 1.3 : raioNo, 0, Math.PI * 2);
        ctx.fill();
      });
      ctx.shadowBlur = 0;
      for (const i of MALHA.iris) {
        // Íris com anel e pupila, como um olho de verdade.
        ctx.strokeStyle = 'rgba(165, 243, 252, 0.9)';
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.arc(pontos[i].x, pontos[i].y, Math.max(3, escala * 0.032), 0, Math.PI * 2);
        ctx.stroke();
        ctx.fillStyle = 'rgba(207, 250, 254, 0.95)';
        ctx.beginPath();
        ctx.arc(pontos[i].x, pontos[i].y, Math.max(1.6, escala * 0.014), 0, Math.PI * 2);
        ctx.fill();
      }
      // Botões da camisa.
      for (const nome of BOTOES) {
        const p = pontos[nome];
        ctx.strokeStyle = 'rgba(253, 224, 71, 0.9)';
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.arc(p.x, p.y, Math.max(2.5, escala * 0.02), 0, Math.PI * 2);
        ctx.stroke();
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
