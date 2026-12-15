import { afterEach, describe, expect, it, vi } from "vitest";
import {
  agruparFerramentas,
  listarFerramentas,
  type FerramentaAlfred,
} from "./ferramentas-api";

afterEach(() => vi.unstubAllGlobals());

function item(
  nome: string,
  tipo: "leitura" | "local" | "externa",
): FerramentaAlfred {
  return {
    nome,
    descricao: `Descrição de ${nome}`,
    tipo,
    pede_confirmacao: tipo === "externa",
    integracao: null,
    integracao_ligada: true,
    nota: null,
  };
}

describe("agruparFerramentas", () => {
  it("separa leitura de externa e mantém a ordem do servidor", () => {
    const grupos = agruparFerramentas([
      item("a", "leitura"),
      item("b", "externa"),
      item("c", "leitura"),
      item("d", "local"),
    ]);
    expect(grupos.leitura.map((f) => f.nome)).toEqual(["a", "c"]);
    expect(grupos.local.map((f) => f.nome)).toEqual(["d"]);
    expect(grupos.externa.map((f) => f.nome)).toEqual(["b"]);
  });
});

describe("listarFerramentas", () => {
  it("lê a lista de /alfred/ferramentas", async () => {
    vi.stubGlobal("localStorage", { getItem: () => null });
    const fetchFalso = vi
      .fn()
      .mockResolvedValue(
        new Response(JSON.stringify({ ferramentas: [item("x", "leitura")] })),
      );
    vi.stubGlobal("fetch", fetchFalso);

    const lista = await listarFerramentas();

    expect(lista.map((f) => f.nome)).toEqual(["x"]);
    expect(String(fetchFalso.mock.calls[0][0])).toContain(
      "/alfred/ferramentas",
    );
  });

  it("falha com mensagem em pt-BR quando o servidor erra", async () => {
    vi.stubGlobal("localStorage", { getItem: () => null });
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("boom", { status: 500 })),
    );

    await expect(listarFerramentas()).rejects.toThrow(/ferramentas|500|Tente/i);
  });
});
