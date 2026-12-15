import { apiFetch } from "./api";
import { mensagemDeErro } from "./configuracoes-alfred";
import { ferramentas as tx } from "../i18n/pt-BR/ferramentas";

export interface FerramentaAlfred {
  nome: string;
  descricao: string;
  tipo: "leitura" | "local" | "externa";
  pede_confirmacao: boolean;
  integracao: string | null;
  integracao_ligada: boolean;
  nota: string | null;
}

export interface GruposDeFerramentas {
  leitura: FerramentaAlfred[];
  local: FerramentaAlfred[];
  externa: FerramentaAlfred[];
}

export async function listarFerramentas(): Promise<FerramentaAlfred[]> {
  const res = await apiFetch("/alfred/ferramentas");
  if (!res.ok) throw new Error(await mensagemDeErro(res, tx.erro));
  const dados = (await res.json()) as { ferramentas: FerramentaAlfred[] };
  return dados.ferramentas;
}

/** Separa as que só leem das que agem fora do Alfred, mantendo a ordem do servidor. */
export function agruparFerramentas(
  lista: readonly FerramentaAlfred[],
): GruposDeFerramentas {
  return {
    leitura: lista.filter((f) => f.tipo === "leitura"),
    local: lista.filter((f) => f.tipo === "local"),
    externa: lista.filter((f) => f.tipo === "externa"),
  };
}
