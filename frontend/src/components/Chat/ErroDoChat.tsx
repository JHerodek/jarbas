import { alfredChat } from '../../i18n/pt-BR/alfred-chat';

interface ErroDoChatProps {
  mensagem: string;
  /** Sem ele, o botão de tentar de novo não aparece (erro do microfone, por exemplo). */
  aoTentarDeNovo?: () => void;
  aoFechar: () => void;
}

/** Falha ao falar com o motor: fica na tela até o usuário agir (um aviso passageiro some e a
 * conversa parece ter ignorado a mensagem). */
export function ErroDoChat({ mensagem, aoTentarDeNovo, aoFechar }: ErroDoChatProps) {
  return (
    <div
      role="alert"
      className="flex items-start gap-3 rounded-xl px-4 py-3 text-sm"
      style={{
        background: 'var(--color-bg-secondary)',
        border: '1px solid var(--color-error)',
        color: 'var(--color-text)',
      }}
    >
      <p className="flex-1 leading-snug">{mensagem}</p>
      {aoTentarDeNovo && (
        <button
          type="button"
          onClick={aoTentarDeNovo}
          className="shrink-0 rounded-lg px-3 py-1 cursor-pointer"
          style={{ border: '1px solid var(--color-border)', color: 'var(--color-text)' }}
        >
          {alfredChat.tentarDeNovo}
        </button>
      )}
      <button
        type="button"
        onClick={aoFechar}
        className="shrink-0 rounded-lg px-2 py-1 cursor-pointer"
        style={{ color: 'var(--color-text-secondary)' }}
      >
        {alfredChat.fecharErro}
      </button>
    </div>
  );
}
