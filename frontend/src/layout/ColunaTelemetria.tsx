import { useEffect, useState } from 'react';
import { central } from '../i18n/pt-BR/central';
import { fetchSpeechHealth } from '../lib/api';
import { buscarTelemetria, type SnapshotTelemetria } from '../lib/telemetria-api';

// Intervalo da atualização da coluna (CA-16).
export const INTERVALO_TELEMETRIA_MS = 2000;

export interface CartaoTelemetria {
  id: 'carga' | 'vazao' | 'voz' | 'ferramentas';
  valor: string;
  detalhe: string;
}

const TITULOS: Record<CartaoTelemetria['id'], { titulo: string; descricao: string }> = {
  carga: { titulo: central.telemetria.cargaTitulo, descricao: central.telemetria.cargaDescricao },
  vazao: { titulo: central.telemetria.vazaoTitulo, descricao: central.telemetria.vazaoDescricao },
  voz: { titulo: central.telemetria.vozTitulo, descricao: central.telemetria.vozDescricao },
  ferramentas: {
    titulo: central.telemetria.ferramentasTitulo,
    descricao: central.telemetria.ferramentasDescricao,
  },
};

const arredondar = (valor: number) => Math.round(valor);

/** Cartões da coluna a partir da foto da rota. Sem dado, cada valor mostra um traço. */
export function montarCartoes(
  foto: SnapshotTelemetria | null,
  vozDisponivel: boolean | null,
): CartaoTelemetria[] {
  const t = central.telemetria;
  const emUso = foto?.ferramentas_em_uso ?? [];
  return [
    {
      id: 'carga',
      valor: foto ? `${arredondar(foto.cpu_percentual)}%` : t.semDados,
      detalhe: foto
        ? `RAM ${arredondar(foto.ram_percentual)}% · ${foto.ram_usada_mb} de ${foto.ram_total_mb} MB`
        : t.semDados,
    },
    {
      id: 'vazao',
      valor:
        foto?.tokens_por_segundo != null ? `${foto.tokens_por_segundo} tok/s` : t.semDados,
      detalhe:
        foto?.latencia_primeiro_token_ms != null
          ? `resposta do motor em ${foto.latencia_primeiro_token_ms} ms`
          : t.semResposta,
    },
    {
      id: 'voz',
      valor: vozDisponivel === null ? t.semDados : vozDisponivel ? t.vozPronta : t.vozIndisponivel,
      detalhe: vozDisponivel ? t.vozDetalheOk : t.vozDetalheNao,
    },
    {
      id: 'ferramentas',
      valor: foto ? `${emUso.length} ativas` : t.semDados,
      detalhe: emUso.length > 0 ? emUso.join(', ') : t.ferramentasNenhuma,
    },
  ];
}

/** Coluna à direita com um cartão por indicador, medido neste computador. Recolhe em telas estreitas. */
export function ColunaTelemetria() {
  const [foto, setFoto] = useState<SnapshotTelemetria | null>(null);
  const [voz, setVoz] = useState<boolean | null>(null);

  useEffect(() => {
    let ativo = true;
    const atualizar = () => {
      buscarTelemetria()
        .then((nova) => {
          if (ativo) setFoto(nova);
        })
        .catch(() => {
          if (ativo) setFoto(null);
        });
      fetchSpeechHealth()
        .then((estado) => {
          if (ativo) setVoz(estado.available);
        })
        .catch(() => {
          if (ativo) setVoz(false);
        });
    };
    atualizar();
    const id = window.setInterval(atualizar, INTERVALO_TELEMETRIA_MS);
    return () => {
      ativo = false;
      window.clearInterval(id);
    };
  }, []);

  return <CartoesTelemetria cartoes={montarCartoes(foto, voz)} />;
}

/** Apresentação pura dos cartões, compacta (grade 2x2), separada do polling para teste. */
export function CartoesTelemetria({ cartoes }: { cartoes: CartaoTelemetria[] }) {
  return (
    <aside aria-label={central.telemetria.titulo} className="flex shrink-0 flex-col gap-2">
      <h2 className="titulo-painel">{central.telemetria.titulo}</h2>
      <div className="grid grid-cols-2 gap-2">
        {cartoes.map((cartao) => (
          <section
            key={cartao.id}
            data-cartao={cartao.id}
            title={TITULOS[cartao.id].descricao}
            className="min-w-0 rounded-md border border-[var(--color-border)] px-2 py-1.5"
          >
            <h3 className="truncate text-[10px] uppercase tracking-wide text-[var(--color-text-tertiary)]">
              {TITULOS[cartao.id].titulo}
            </h3>
            <p className="truncate text-sm font-semibold text-[var(--color-accent)]">{cartao.valor}</p>
            <p className="truncate text-[10px] text-[var(--color-text-tertiary)]" title={cartao.detalhe}>
              {cartao.detalhe}
            </p>
          </section>
        ))}
      </div>
      <p className="text-[10px] text-[var(--color-text-tertiary)]">{central.telemetria.aviso}</p>
    </aside>
  );
}
