"""Testes do chat com ferramentas (F7-T02): laço, portão, rotas e regras iguais para os motores.

Motores, Outlook e navegador são falsos: nenhum teste envia nada nem abre página real.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openjarvis.core.types import Message
from openjarvis.engine._stubs import InferenceEngine

from alfred import chat as alfred_chat
from alfred.chat import MAX_RODADAS, MENSAGEM_CICLO, TurnoChat, conversar, registrar_rotas_chat
from alfred.connectors.outlook_web import EmailCompleto
from alfred.tools.catalogo import ESQUEMAS, esquemas_para_motor
from alfred.tools.confirm import PortaoConfirmacao
from alfred.tools.email_reply import criar_ferramenta_responder
from alfred.tools.open_claude import NOME_FERRAMENTA as NOME_ABRIR
from alfred.tools.open_claude import criar_ferramenta_abrir_claude
from alfred.tools.registry import Ferramenta, TipoFerramenta

ORIGEM_PROPRIA = "http://127.0.0.1:8765"
TURNO = [TurnoChat("user", "Oi")]


class MotorRoteiro(InferenceEngine):  # type: ignore[misc]
    """Motor falso: devolve respostas prontas e guarda o que recebeu."""

    engine_id = "roteiro"

    def __init__(self, nome: str, respostas: Sequence[dict[str, Any]]) -> None:
        self.nome = nome
        self._respostas = list(respostas)
        self.recebidas: list[list[Message]] = []
        self.ferramentas_recebidas: list[Any] = []

    def generate(self, messages: Sequence[Message], *, model: str, **kwargs: Any) -> dict[str, Any]:
        self.recebidas.append(list(messages))
        self.ferramentas_recebidas.append(kwargs.get("tools"))
        resposta = self._respostas.pop(0) if self._respostas else {"content": "fim"}
        return {**resposta, "motor": self.nome}

    async def stream(self, messages: Sequence[Message], *, model: str, **kwargs: Any) -> Any:
        yield self.generate(messages, model=model, **kwargs)["content"]

    def list_models(self) -> list[str]:
        return ["modelo"]

    def health(self) -> bool:
        return True


def _chamada(nome: str, argumentos: Mapping[str, Any] | None = None, id_: str = "c1") -> dict:
    return {"id": id_, "name": nome, "arguments": json.dumps(argumentos or {})}


def _portao(ferramentas: Mapping[str, Ferramenta]) -> PortaoConfirmacao:
    return PortaoConfirmacao(ferramentas)


def _email_falso(enviados: list[tuple[str, str]]) -> Ferramenta:
    email = EmailCompleto(
        id="m1",
        remetente="Ana Souza",
        assunto="Reunião",
        data="14/12/2026",
        corpo="Pode ser amanhã?",
        url="https://outlook.example/m1",
    )

    def enviar(id_mensagem: str, texto: str) -> None:
        enviados.append((id_mensagem, texto))

    class Enviador:
        def enviar(self, id_mensagem: str, texto: str) -> None:
            enviar(id_mensagem, texto)

    return criar_ferramenta_responder(Enviador(), lambda _id: email)


def test_ferramenta_de_leitura_roda_direto(tmp_path: Path) -> None:
    abertos: list[str] = []
    portao = _portao(
        {NOME_ABRIR: criar_ferramenta_abrir_claude(lambda url: abertos.append(url) or True)}
    )
    motor = MotorRoteiro(
        "nuvem",
        [{"content": "", "tool_calls": [_chamada(NOME_ABRIR)]}, {"content": "Abri o Claude."}],
    )

    resposta = conversar(TURNO, motor=motor, modelo="m", portao=portao)

    assert resposta.texto == "Abri o Claude."
    assert abertos == ["https://claude.ai"]
    assert resposta.acoes_pendentes == []


def test_ferramenta_externa_espera_confirmacao() -> None:
    enviados: list[tuple[str, str]] = []
    portao = _portao({"responder_email": _email_falso(enviados)})
    motor = MotorRoteiro(
        "nuvem",
        [
            {
                "content": "",
                "tool_calls": [_chamada("responder_email", {"id": "m1", "texto": "Pode sim."})],
            },
            {"content": "Preparei a resposta para sua confirmação."},
        ],
    )

    resposta = conversar(TURNO, motor=motor, modelo="m", portao=portao)

    assert enviados == []
    assert len(resposta.acoes_pendentes) == 1
    acao = resposta.acoes_pendentes[0]
    assert "Ana Souza" in acao.texto and "Pode sim." in acao.texto
    # Ao motor volta só a pendência, nunca o envio.
    resultado_ao_motor = [m for m in motor.recebidas[1] if m.role.value == "tool"][0]
    assert resultado_ao_motor.content == alfred_chat.MENSAGEM_AGUARDANDO

    portao.confirmar(acao.id)
    assert enviados == [("m1", "Pode sim.")]
    with pytest.raises(alfred_chat.ErroPortao):
        portao.confirmar(acao.id)
    assert enviados == [("m1", "Pode sim.")]


def test_ferramenta_fora_da_lista(tmp_path: Path) -> None:
    rodou: list[str] = []
    portao = _portao(
        {NOME_ABRIR: criar_ferramenta_abrir_claude(lambda url: rodou.append(url) or True)}
    )
    motor = MotorRoteiro(
        "nuvem",
        [{"content": "", "tool_calls": [_chamada("apagar_tudo")]}, {"content": "Não posso."}],
    )

    conversar(TURNO, motor=motor, modelo="m", portao=portao)

    assert rodou == []
    resultado = [m for m in motor.recebidas[1] if m.role.value == "tool"][0]
    assert "Ferramenta inexistente: apagar_tudo" in resultado.content


def test_limite_de_rodadas() -> None:
    portao = _portao({NOME_ABRIR: criar_ferramenta_abrir_claude(lambda url: True)})
    ciclo = {"content": "", "tool_calls": [_chamada(NOME_ABRIR)]}
    motor = MotorRoteiro("nuvem", [ciclo] * (MAX_RODADAS + 3))

    resposta = conversar(TURNO, motor=motor, modelo="m", portao=portao)

    assert resposta.texto == MENSAGEM_CICLO
    assert len(motor.recebidas) == MAX_RODADAS


def test_mesmas_regras_para_os_motores() -> None:
    """Gemini (nuvem) e Foundry (local) recebem a mesma lista e o mesmo portão."""
    enviados: list[tuple[str, str]] = []
    ferramentas = {"responder_email": _email_falso(enviados)}
    respostas = [
        {"content": "", "tool_calls": [_chamada("responder_email", {"id": "m1", "texto": "x"})]},
        {"content": "ok"},
    ]
    nuvem = MotorRoteiro("nuvem", list(respostas))
    local = MotorRoteiro("foundry", list(respostas))

    res_nuvem = conversar(TURNO, motor=nuvem, modelo="m", portao=_portao(ferramentas))
    res_local = conversar(TURNO, motor=local, modelo="m", portao=_portao(ferramentas))

    assert nuvem.ferramentas_recebidas[0] == local.ferramentas_recebidas[0]
    assert [a.texto for a in res_nuvem.acoes_pendentes] == [
        a.texto for a in res_local.acoes_pendentes
    ]
    assert enviados == []


def test_esquemas_so_das_ferramentas_da_lista() -> None:
    catalogo = {NOME_ABRIR: criar_ferramenta_abrir_claude(lambda url: True)}

    esquemas = esquemas_para_motor(catalogo)

    assert [e["function"]["name"] for e in esquemas] == [NOME_ABRIR]
    assert esquemas == [ESQUEMAS[NOME_ABRIR]]


def _app(portao: PortaoConfirmacao, motor: InferenceEngine) -> TestClient:
    app = FastAPI()
    registrar_rotas_chat(
        app,
        motor=motor,
        modelo="m",
        portao=portao,
        origens=frozenset({ORIGEM_PROPRIA}),
    )
    return TestClient(app)


def test_confirmacao_recusa_outra_origem() -> None:
    enviados: list[tuple[str, str]] = []
    portao = _portao({"responder_email": _email_falso(enviados)})
    acao = portao.solicitar(
        alfred_chat.ChamadaFerramenta("responder_email", {"id": "m1", "texto": "x"})
    ).acao
    assert acao is not None
    cliente = _app(portao, MotorRoteiro("nuvem", []))

    recusado = cliente.post(
        f"/alfred/acoes/{acao.id}/confirmar", headers={"Origin": "https://site-estranho.example"}
    )

    assert recusado.status_code == 403
    assert enviados == []
    aceito = cliente.post(f"/alfred/acoes/{acao.id}/confirmar", headers={"Origin": ORIGEM_PROPRIA})
    assert aceito.status_code == 200
    assert enviados == [("m1", "x")]


def test_rota_chat_devolve_texto_motor_e_acoes() -> None:
    enviados: list[tuple[str, str]] = []
    portao = _portao({"responder_email": _email_falso(enviados)})
    motor = MotorRoteiro(
        "nuvem",
        [
            {
                "content": "",
                "tool_calls": [_chamada("responder_email", {"id": "m1", "texto": "y"})],
            },
            {"content": "Pronto."},
        ],
    )
    cliente = _app(portao, motor)

    dados = cliente.post(
        "/alfred/chat", json={"mensagens": [{"papel": "user", "texto": "responda"}]}
    ).json()

    assert dados["texto"] == "Pronto."
    assert dados["motor"] == "nuvem"
    assert len(dados["acoes_pendentes"]) == 1
    assert cliente.get("/alfred/acoes").json()["acoes"][0]["estado"] == "aguardando"
    assert enviados == []


def test_rota_recusar_nao_roda_a_acao() -> None:
    enviados: list[tuple[str, str]] = []
    portao = _portao({"responder_email": _email_falso(enviados)})
    acao = portao.solicitar(
        alfred_chat.ChamadaFerramenta("responder_email", {"id": "m1", "texto": "x"})
    ).acao
    assert acao is not None
    cliente = _app(portao, MotorRoteiro("nuvem", []))

    dados = cliente.post(f"/alfred/acoes/{acao.id}/recusar").json()

    assert dados["mensagem"] == "Recusado. Nada foi feito."
    assert enviados == []


def test_entrada_invalida_e_recusada() -> None:
    cliente = _app(_portao({}), MotorRoteiro("nuvem", []))

    assert cliente.post("/alfred/chat", json={"mensagens": []}).status_code == 422
    assert (
        cliente.post(
            "/alfred/chat", json={"mensagens": [{"papel": "system", "texto": "x"}]}
        ).status_code
        == 422
    )


def test_atalho_abrir_claude_roda_sem_motor() -> None:
    abertos: list[str] = []
    portao = _portao(
        {NOME_ABRIR: criar_ferramenta_abrir_claude(lambda url: abertos.append(url) or True)}
    )
    cliente = _app(portao, MotorRoteiro("nuvem", []))

    dados = cliente.post("/alfred/atalhos/abrir-claude", headers={"Origin": ORIGEM_PROPRIA}).json()

    assert abertos == ["https://claude.ai"]
    assert dados["mensagem"] == "Abri o Claude no navegador."
    assert (
        cliente.post(
            "/alfred/atalhos/abrir-claude", headers={"Origin": "https://x.example"}
        ).status_code
        == 403
    )


def test_historico_enviado_ao_motor_vem_limpo_e_curto() -> None:
    """Privacidade: assinatura, telefone e e-mail do histórico não chegam ao motor."""
    motor = MotorRoteiro("nuvem", [{"content": "ok"}])
    historico = [
        TurnoChat(
            "user",
            "Resuma isto.\n-- \nAna Souza\nTel.: (11) 99999-1234\nana.souza@empresa.example\n"
            "De: outra pessoa\nEnviado: segunda-feira\nAssunto: antigo",
        ),
    ] + [TurnoChat("assistant", f"turno {i}") for i in range(30)]

    conversar(historico, motor=motor, modelo="m", portao=_portao({}))

    enviadas = motor.recebidas[0]
    textos = " ".join(str(m.content) for m in enviadas)
    assert "99999-1234" not in textos
    assert "ana.souza@empresa.example" not in textos
    assert "turno 0" not in textos  # só os 10 últimos turnos seguem
    assert "turno 29" in textos


def test_limite_de_chamadas_por_rodada() -> None:
    """Auditoria: mais de 5 ações numa rodada não rodam; as demais recebem o aviso."""
    abertos: list[str] = []
    portao = _portao(
        {NOME_ABRIR: criar_ferramenta_abrir_claude(lambda url: abertos.append(url) or True)}
    )
    muitas = [_chamada(NOME_ABRIR, id_=f"c{i}") for i in range(8)]
    motor = MotorRoteiro("nuvem", [{"content": "", "tool_calls": muitas}, {"content": "fim"}])

    conversar(TURNO, motor=motor, modelo="m", portao=portao)

    assert len(abertos) == alfred_chat.MAX_CHAMADAS_POR_RODADA
    resultados = [m.content for m in motor.recebidas[1] if m.role.value == "tool"]
    assert resultados[-1] == alfred_chat.MENSAGEM_LIMITE_CHAMADAS


def test_rotas_de_chat_e_acoes_recusam_origem_estranha() -> None:
    cliente = _app(_portao({}), MotorRoteiro("nuvem", []))
    corpo = {"mensagens": [{"papel": "user", "texto": "Oi"}]}

    assert cliente.get("/alfred/acoes", headers={"Origin": "https://x.example"}).status_code == 403
    assert (
        cliente.post(
            "/alfred/chat", json=corpo, headers={"Origin": "https://x.example"}
        ).status_code
        == 403
    )
    assert cliente.get("/alfred/acoes", headers={"Origin": ORIGEM_PROPRIA}).status_code == 200


def test_confirmar_mostra_o_que_a_ferramenta_devolveu_e_nao_um_feito_falso() -> None:
    falha = Ferramenta(
        "desligar_teste",
        TipoFerramenta.EXTERNA,
        "Desliga",
        lambda _a: "Não consegui agendar o desligamento.",
        lambda _a: "Desligar o computador.",
    )
    portao = _portao({"desligar_teste": falha})
    acao = portao.solicitar(alfred_chat.ChamadaFerramenta("desligar_teste", {})).acao
    assert acao is not None
    cliente = _app(portao, MotorRoteiro("nuvem", []))

    resposta = cliente.post(
        f"/alfred/acoes/{acao.id}/confirmar", headers={"Origin": ORIGEM_PROPRIA}
    )

    assert resposta.json()["mensagem"] == "Não consegui agendar o desligamento."


def test_erro_inesperado_de_ferramenta_e_logado_so_com_o_tipo(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def quebra(_argumentos: Mapping[str, Any]) -> str:
        raise RuntimeError("C:\\Users\\pessoa\\segredo.txt")

    ferramenta = Ferramenta(
        nome="quebra",
        tipo=TipoFerramenta.LEITURA,
        descricao="Ferramenta que sempre falha.",
        executor=quebra,
        descrever=lambda _argumentos: "Falhar",
    )
    motor = MotorRoteiro(
        "nuvem", [{"content": "", "tool_calls": [_chamada("quebra")]}, {"content": "ok"}]
    )

    with caplog.at_level("WARNING", logger="alfred.chat"):
        conversar(TURNO, motor=motor, modelo="m", portao=_portao({"quebra": ferramenta}))

    assert "quebra falhou: RuntimeError" in caplog.text
    assert "segredo" not in caplog.text
    resultado = [m for m in motor.recebidas[1] if m.role.value == "tool"][0]
    assert resultado.content == alfred_chat.MENSAGEM_ERRO_FERRAMENTA


class MotorQueFalha(InferenceEngine):  # type: ignore[misc]
    """Motor falso que levanta um erro com código HTTP, como o SDK do Gemini."""

    engine_id = "falha"

    def __init__(self, codigo: int | None) -> None:
        self._codigo = codigo

    def generate(self, messages: Sequence[Message], *, model: str, **kwargs: Any) -> dict[str, Any]:
        erro = RuntimeError("detalhe interno com a chave AIzaSEGREDO")
        if self._codigo is not None:
            erro.code = self._codigo  # type: ignore[attr-defined]
        raise erro

    async def stream(self, messages: Sequence[Message], *, model: str, **kwargs: Any) -> Any:
        yield ""

    def list_models(self) -> list[str]:
        return ["m"]

    def health(self) -> bool:
        return True


@pytest.mark.parametrize(
    ("codigo", "trecho"),
    [
        (401, "recusou a chave"),
        (404, "não achou o modelo"),
        (400, "recusou o pedido (erro 400)"),
        (503, "com problema (erro 503)"),
        (None, "falhou (RuntimeError)"),
    ],
)
def test_falha_do_motor_vira_mensagem_em_portugues_e_sem_segredo(
    codigo: int | None, trecho: str, caplog: pytest.LogCaptureFixture
) -> None:
    cliente = _app(_portao({}), MotorQueFalha(codigo))

    with caplog.at_level("WARNING", logger="alfred.chat"):
        resposta = cliente.post(
            "/alfred/chat", json={"mensagens": [{"papel": "user", "texto": "oi"}]}
        )

    assert resposta.status_code == 502
    assert trecho in resposta.json()["detail"]
    assert "AIza" not in resposta.text
    assert "AIza" not in caplog.text
