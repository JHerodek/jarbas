import { useState } from 'react';
import { decidirAcaoAlfred, type AcaoAlfred } from '../../lib/chat-alfred';
import { alfredChat } from '../../i18n/pt-BR/alfred-chat';

/**
 * Cartão de uma ação externa pendente. Mostra o texto exato que será feito e só roda depois
 * de o usuário confirmar aqui (o servidor exige a confirmação; este cartão é só a tela).
 */
export function CartaoAcao({ acao }: { acao: AcaoAlfred }) {
  const [estado, setEstado] = useState(acao.estado);
  const [mensagem, setMensagem] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const decidida = estado !== 'aguardando';

  const decidir = async (decisao: 'confirmar' | 'recusar') => {
    setOcupado(true);
    try {
      const resposta = await decidirAcaoAlfred(acao.id, decisao);
      setEstado(resposta.estado);
      setMensagem(resposta.mensagem);
    } catch (erro) {
      setEstado('falhou');
      setMensagem(erro instanceof Error ? erro.message : alfredChat.falhaDecisao);
    } finally {
      setOcupado(false);
    }
  };

  return (
    <section
      aria-label={alfredChat.cartao.titulo}
      className="my-3 flex flex-col gap-2 rounded-md border border-[var(--color-border)] p-3"
    >
      <p className="text-sm font-medium">{alfredChat.cartao.titulo}</p>
      <p className="whitespace-pre-wrap text-sm">{acao.texto}</p>
      {decidida ? (
        <p role="status" className="text-xs text-[var(--color-text-tertiary)]">
          {mensagem}
        </p>
      ) : (
        <div className="flex gap-2">
          <button
            type="button"
            disabled={ocupado}
            onClick={() => void decidir('confirmar')}
            className="rounded-md px-3 py-1 text-sm text-[var(--color-accent)]"
          >
            {ocupado ? alfredChat.cartao.decidindo : alfredChat.cartao.confirmar}
          </button>
          <button
            type="button"
            disabled={ocupado}
            onClick={() => void decidir('recusar')}
            className="rounded-md px-3 py-1 text-sm"
          >
            {alfredChat.cartao.recusar}
          </button>
        </div>
      )}
    </section>
  );
}
