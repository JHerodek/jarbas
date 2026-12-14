import { navegacao } from '../i18n/pt-BR/navegacao';

interface Props {
  visivel: boolean;
  onTentar: () => void;
}

/** Aviso fixo quando o servidor que serviu a tela não responde. */
export function BannerSemServidor({ visivel, onTentar }: Props) {
  if (!visivel) return null;
  return (
    <div
      role="alert"
      className="flex items-center gap-3 px-4 py-2 text-sm shrink-0"
      style={{
        background: 'color-mix(in srgb, var(--color-error) 8%, transparent)',
        borderBottom: '1px solid color-mix(in srgb, var(--color-error) 15%, transparent)',
        color: 'var(--color-text)',
      }}
    >
      <span
        className="w-1.5 h-1.5 rounded-full shrink-0"
        style={{ background: 'var(--color-error)' }}
      />
      <span>
        <strong>{navegacao.layout.semConexao}</strong>. {navegacao.layout.semConexaoDica}
      </span>
      <button
        type="button"
        onClick={onTentar}
        className="text-sm underline cursor-pointer ml-auto shrink-0"
        style={{ color: 'var(--color-accent)' }}
      >
        {navegacao.layout.tentarDeNovo}
      </button>
    </div>
  );
}
