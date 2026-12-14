import { primeirosPassos as t } from '../i18n/pt-BR/primeiros-passos';

function Passo({ titulo, texto, comando }: { titulo: string; texto: string; comando?: string }) {
  return (
    <section className="flex flex-col gap-2 rounded-lg border p-4" style={{ borderColor: 'var(--color-border)' }}>
      <h2 className="text-sm font-semibold" style={{ color: 'var(--color-text)' }}>
        {titulo}
      </h2>
      <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
        {texto}
      </p>
      {comando && (
        <pre className="font-mono text-xs rounded-md p-3 overflow-x-auto" style={{ background: 'var(--color-code-bg)' }}>
          <code>{comando}</code>
        </pre>
      )}
    </section>
  );
}

export function GetStartedPage() {
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-4 p-6">
      <header>
        <h1 className="titulo-painel">{t.titulo}</h1>
        <p className="mt-1 text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          {t.descricao}
        </p>
      </header>

      <p className="text-sm rounded-md p-3" style={{ background: 'var(--color-accent-amber-subtle)', color: 'var(--color-text)' }}>
        {t.emConstrucao}
      </p>

      <Passo titulo={t.passo1Titulo} texto={t.passo1Texto} comando="uv sync" />
      <Passo titulo={t.passo2Titulo} texto={t.passo2Texto} />
      <Passo titulo={t.passo3Titulo} texto={t.passo3Texto} comando="uv run alfred" />
      <Passo titulo={t.offlineTitulo} texto={t.offlineTexto} />
      <Passo titulo={t.privacidadeTitulo} texto={t.privacidadeTexto} />
    </div>
  );
}
