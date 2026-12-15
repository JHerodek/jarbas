import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { toast } from 'sonner';
import {
  apagarAutomacao,
  criarAutomacao,
  definirAutomacaoAtiva,
  editarAutomacao,
  listarAutomacoes,
  type Automacao,
} from '../../lib/automacoes-api';
import { automacoes as tx } from '../../i18n/pt-BR/automacoes';
import { criarUmaPorVez } from '../../lib/uma-por-vez';

const formatoHorario = /^([01]\d|2[0-3]):[0-5]\d$/;

export function PainelAutomacoes() {
  const [lista, setLista] = useState<Automacao[]>([]);
  const [funcoes, setFuncoes] = useState<string[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [nome, setNome] = useState('');
  const [funcao, setFuncao] = useState('');
  const [horario, setHorario] = useState('07:30');
  const [dias, setDias] = useState('todos');
  const [editandoId, setEditandoId] = useState<string | null>(null);
  const [editHorario, setEditHorario] = useState('');
  const [editDias, setEditDias] = useState('');
  const [ocupado, setOcupado] = useState(false);
  const umaPorVez = useMemo(() => criarUmaPorVez(setOcupado), []);

  const recarregar = async () => {
    const dados = await listarAutomacoes();
    setLista(dados.automacoes);
    setFuncoes(dados.funcoes);
    setFuncao((atual) => atual || dados.funcoes[0] || '');
  };

  useEffect(() => {
    let vivo = true;
    recarregar()
      .catch((erro: Error) => toast.error(erro.message || tx.erroCarregar))
      .finally(() => {
        if (vivo) setCarregando(false);
      });
    return () => {
      vivo = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const executar = async (acao: () => Promise<unknown>) => {
    try {
      await umaPorVez(async () => {
        await acao();
        await recarregar();
      });
    } catch (erro) {
      toast.error(erro instanceof Error ? erro.message : tx.erroSalvar);
    }
  };

  const criar = (evento: FormEvent) => {
    evento.preventDefault();
    if (!formatoHorario.test(horario)) {
      toast.error('Use o horário no formato HH:MM, por exemplo 07:30.');
      return;
    }
    void executar(async () => {
      await criarAutomacao({ nome, funcao, horario, dias });
      setNome('');
    });
  };

  const salvarEdicao = (id: string) => {
    if (!formatoHorario.test(editHorario)) {
      toast.error('Use o horário no formato HH:MM, por exemplo 07:30.');
      return;
    }
    void executar(async () => {
      await editarAutomacao(id, { horario: editHorario, dias: editDias });
      setEditandoId(null);
    });
  };

  const apagar = (id: string) => {
    if (!window.confirm(tx.confirmarApagar)) return;
    void executar(() => apagarAutomacao(id));
  };

  return (
    <section className="mb-8" aria-labelledby="titulo-automacoes">
      <h2 id="titulo-automacoes" className="text-lg font-semibold">{tx.titulo}</h2>
      <p className="text-sm opacity-70 mb-4">{tx.descricao}</p>

      {carregando && <p>{tx.carregando}</p>}
      {!carregando && lista.length === 0 && <p className="mb-4">{tx.vazio}</p>}

      <ul className="space-y-3 mb-6">
        {lista.map((a) => (
          <li key={a.id} className="rounded-md border p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <strong>{a.nome}</strong>{' '}
                <span className="text-sm opacity-70">
                  {a.horario} · {a.dias} · {a.ativa ? tx.ligada : tx.desligada}
                </span>
                {a.ativa && a.proxima_execucao && (
                  <div className="text-xs opacity-70">
                    {tx.proxima}: {new Date(a.proxima_execucao).toLocaleString('pt-BR')}
                  </div>
                )}
                {a.ultimo_erro && <div className="text-xs text-red-600">{tx.falhou}</div>}
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={ocupado}
                  onClick={() => void executar(() => definirAutomacaoAtiva(a.id, !a.ativa))}
                >
                  {a.ativa ? tx.desligar : tx.ligar}
                </button>
                <button
                  type="button"
                  disabled={ocupado}
                  onClick={() => {
                    setEditandoId(a.id);
                    setEditHorario(a.horario);
                    setEditDias(a.dias);
                  }}
                >
                  {tx.editar}
                </button>
                <button type="button" disabled={ocupado} onClick={() => apagar(a.id)}>
                  {tx.apagar}
                </button>
              </div>
            </div>
            {editandoId === a.id && (
              <div className="mt-3 flex flex-wrap items-end gap-2">
                <label className="text-sm">
                  {tx.horario}
                  <input className="block border rounded px-2 py-1" value={editHorario}
                    onChange={(e) => setEditHorario(e.target.value)} />
                </label>
                <label className="text-sm">
                  {tx.dias}
                  <input className="block border rounded px-2 py-1" value={editDias}
                    onChange={(e) => setEditDias(e.target.value)} />
                </label>
                <button type="button" disabled={ocupado} onClick={() => salvarEdicao(a.id)}>
                  {tx.salvar}
                </button>
                <button type="button" onClick={() => setEditandoId(null)}>{tx.cancelar}</button>
              </div>
            )}
            {a.ultimo_resultado && (
              <details className="mt-2 text-sm">
                <summary>{tx.ultimoResultado}</summary>
                <pre className="whitespace-pre-wrap">{a.ultimo_resultado}</pre>
              </details>
            )}
          </li>
        ))}
      </ul>

      <form onSubmit={criar} className="rounded-md border p-3 flex flex-wrap items-end gap-3">
        <h3 className="w-full font-medium">{tx.nova}</h3>
        <label className="text-sm">
          {tx.nome}
          <input required maxLength={200} className="block border rounded px-2 py-1"
            value={nome} onChange={(e) => setNome(e.target.value)} />
        </label>
        <label className="text-sm">
          {tx.funcao}
          <select className="block border rounded px-2 py-1" value={funcao}
            onChange={(e) => setFuncao(e.target.value)}>
            {funcoes.map((f) => (
              <option key={f} value={f}>{tx.funcoes[f] ?? f}</option>
            ))}
          </select>
        </label>
        <label className="text-sm">
          {tx.horario}
          <input className="block border rounded px-2 py-1" value={horario}
            onChange={(e) => setHorario(e.target.value)} />
        </label>
        <label className="text-sm">
          {tx.dias}
          <input className="block border rounded px-2 py-1" value={dias}
            onChange={(e) => setDias(e.target.value)} />
        </label>
        <button type="submit" disabled={!funcao || ocupado}>{tx.criar}</button>
      </form>
    </section>
  );
}
