"""Escolha automática do modelo Gemini mais rápido, descoberta de modelos e reavaliação.

Sem rede real: a API do Google é simulada com `respx` e as medições com funções falsas.
"""

from __future__ import annotations

import threading
from typing import Any

import httpx
import pytest
import respx

from alfred.engines.modelo_rapido import (
    MODELOS_GEMINI,
    URL_MODELOS,
    Escolha,
    Reavaliador,
    descobrir_candidatos,
    escolher_com_descoberta,
    escolher_mais_rapido,
    medir,
)
from alfred.engines.router import RoteadorMotores


class MotorQueResponde:
    def __init__(self, erro: Exception | None = None) -> None:
        self.erro = erro
        self.chamadas: list[dict[str, Any]] = []

    def generate(self, messages: Any, **kwargs: Any) -> dict[str, Any]:
        self.chamadas.append({"messages": messages, **kwargs})
        if self.erro is not None:
            raise self.erro
        return {"content": "ok"}


def _item(nome: str, metodos: list[str] | None = None) -> dict[str, Any]:
    return {
        "name": f"models/{nome}",
        "supportedGenerationMethods": ["generateContent"] if metodos is None else metodos,
    }


def test_escolhe_o_mais_rapido_que_respondeu() -> None:
    tempos = {
        "gemini-flash-lite-latest": 2.0,
        "gemini-flash-latest": 2.0,
        "gemini-3.5-flash-lite": 0.5,
        "gemini-3.1-flash-lite": None,
        "gemini-3-flash-preview": 1.0,
    }

    escolha = escolher_mais_rapido(
        MotorQueResponde(),  # type: ignore[arg-type]
        medidor=lambda _motor, modelo: tempos[modelo],
    )

    assert escolha is not None
    assert escolha.modelo == "gemini-3.5-flash-lite"
    assert "gemini-3.1-flash-lite" not in escolha.tempos


def test_latest_fica_se_o_outro_nao_for_bem_mais_rapido() -> None:
    tempos = {
        "gemini-flash-lite-latest": 1.0,
        "gemini-flash-latest": 1.0,
        "gemini-3.5-flash-lite": 0.8,  # só 20% mais rápido: não troca
        "gemini-3.1-flash-lite": None,
        "gemini-3-flash-preview": None,
    }

    escolha = escolher_mais_rapido(
        MotorQueResponde(),  # type: ignore[arg-type]
        medidor=lambda _motor, modelo: tempos[modelo],
    )

    assert escolha is not None and escolha.modelo == "gemini-flash-lite-latest"


def test_troca_do_latest_quando_o_outro_e_bem_mais_rapido() -> None:
    tempos = {
        "gemini-flash-lite-latest": 1.0,
        "gemini-flash-latest": 1.0,
        "gemini-3.5-flash-lite": 0.7,  # exatamente 30% mais rápido: troca
        "gemini-3.1-flash-lite": None,
        "gemini-3-flash-preview": None,
    }

    escolha = escolher_mais_rapido(
        MotorQueResponde(),  # type: ignore[arg-type]
        medidor=lambda _motor, modelo: tempos[modelo],
    )

    assert escolha is not None and escolha.modelo == "gemini-3.5-flash-lite"


def test_latest_que_falhou_cede_ao_mais_rapido_dos_outros() -> None:
    tempos = {
        "gemini-flash-lite-latest": None,
        "gemini-flash-latest": None,
        "gemini-3.5-flash-lite": 0.9,
        "gemini-3.1-flash-lite": 0.8,
        "gemini-3-flash-preview": None,
    }

    escolha = escolher_mais_rapido(
        MotorQueResponde(),  # type: ignore[arg-type]
        medidor=lambda _motor, modelo: tempos[modelo],
    )

    assert escolha is not None and escolha.modelo == "gemini-3.1-flash-lite"


def test_empate_fica_com_o_primeiro_da_lista() -> None:
    escolha = escolher_mais_rapido(
        MotorQueResponde(),  # type: ignore[arg-type]
        medidor=lambda _motor, _modelo: 1.0,
    )

    assert escolha is not None
    assert escolha.modelo == MODELOS_GEMINI[0]


def test_sem_nenhum_que_responda_devolve_none() -> None:
    assert (
        escolher_mais_rapido(
            MotorQueResponde(),  # type: ignore[arg-type]
            medidor=lambda _motor, _modelo: None,
        )
        is None
    )


def test_medicao_usa_pergunta_fixa_sem_conteudo_do_usuario() -> None:
    motor = MotorQueResponde()

    tempo = medir(motor, "gemini-flash-latest")  # type: ignore[arg-type]

    assert tempo is not None and tempo >= 0
    chamada = motor.chamadas[0]
    assert chamada["model"] == "gemini-flash-latest"
    assert chamada["max_tokens"] == 16
    assert chamada["messages"][0].content == "Responda só: ok"


def test_medicao_com_erro_vira_none() -> None:
    assert medir(MotorQueResponde(erro=RuntimeError("404")), "x") is None  # type: ignore[arg-type]


@respx.mock
def test_descoberta_inclui_modelos_flash_novos_e_ignora_o_resto() -> None:
    rota = respx.get(URL_MODELOS).mock(
        return_value=httpx.Response(
            200,
            json={
                "models": [
                    _item("gemini-3.8-flash"),
                    _item("gemini-3.7-flash"),
                    _item("gemini-3.5-flash-lite"),  # já é fixo
                    _item("gemini-2.5-flash-preview-tts"),
                    _item("gemini-2.5-flash-image"),
                    _item("gemini-3.1-flash-live-preview"),
                    _item("gemini-3-pro-image"),
                    _item("gemini-3.9-pro"),
                    _item("gemma-4-31b-it"),
                    _item("gemini-4-flash", metodos=["embedContent"]),
                ]
            },
        )
    )

    candidatos = descobrir_candidatos("chave-falsa")

    assert candidatos == [*MODELOS_GEMINI, "gemini-3.8-flash", "gemini-3.7-flash"]
    assert rota.calls[0].request.headers["x-goog-api-key"] == "chave-falsa"
    assert "chave-falsa" not in str(rota.calls[0].request.url)


@respx.mock
def test_descoberta_com_falha_de_rede_ou_chave_invalida_mantem_os_fixos() -> None:
    respx.get(URL_MODELOS).mock(return_value=httpx.Response(403, json={}))
    assert descobrir_candidatos("chave") == list(MODELOS_GEMINI)

    respx.get(URL_MODELOS).mock(side_effect=httpx.ConnectError("sem rede"))
    assert descobrir_candidatos("chave") == list(MODELOS_GEMINI)

    respx.get(URL_MODELOS).mock(return_value=httpx.Response(200, text="não é json"))
    assert descobrir_candidatos("chave") == list(MODELOS_GEMINI)


def test_descoberta_sem_chave_nao_chama_a_rede() -> None:
    assert descobrir_candidatos(None) == list(MODELOS_GEMINI)


@respx.mock
def test_escolha_com_descoberta_mede_tambem_os_novos() -> None:
    respx.get(URL_MODELOS).mock(
        return_value=httpx.Response(200, json={"models": [_item("gemini-3.8-flash")]})
    )
    medidos: list[str] = []

    def medidor(_motor: Any, modelo: str) -> float:
        medidos.append(modelo)
        return 0.1 if modelo == "gemini-3.8-flash" else 1.0

    escolha = escolher_com_descoberta(
        MotorQueResponde(),  # type: ignore[arg-type]
        "chave",
        medidor=medidor,
    )

    assert escolha is not None and escolha.modelo == "gemini-3.8-flash"
    assert "gemini-3.8-flash" in medidos


class RoteadorFalso:
    def __init__(self) -> None:
        self.modelos: list[str] = []

    def definir_modelo_nuvem(self, modelo: str) -> None:
        self.modelos.append(modelo)


def _reavaliador(
    tempo: list[float], escolhas: list[Escolha | None]
) -> tuple[Reavaliador, RoteadorFalso]:
    roteador = RoteadorFalso()
    fila = list(escolhas)
    reavaliador = Reavaliador(
        roteador,
        MotorQueResponde(),  # type: ignore[arg-type]
        escolher=lambda _motor: fila.pop(0),
        espera_minima=300.0,
        relogio=lambda: tempo[0],
    )
    return reavaliador, roteador


def test_reavaliacao_aplica_o_modelo_escolhido() -> None:
    reavaliador, roteador = _reavaliador([0.0], [Escolha("gemini-3.8-flash", {})])

    reavaliador.executar()

    assert roteador.modelos == ["gemini-3.8-flash"]


def test_reavaliacao_sem_resultado_mantem_o_modelo_atual() -> None:
    reavaliador, roteador = _reavaliador([0.0], [None])

    reavaliador.executar()

    assert roteador.modelos == []


def test_pedido_por_falha_roda_e_respeita_a_espera_minima() -> None:
    tempo = [1000.0]
    reavaliador, roteador = _reavaliador(
        tempo, [Escolha("a", {}), Escolha("b", {}), Escolha("c", {})]
    )
    rodou = threading.Event()
    original = reavaliador.executar

    def executar() -> Escolha | None:
        resultado = original()
        rodou.set()
        return resultado

    reavaliador.executar = executar  # type: ignore[method-assign]
    fio = reavaliador.iniciar()

    reavaliador.pedir()
    assert rodou.wait(5)
    assert roteador.modelos == ["a"]

    # Segundo pedido logo depois: dentro da espera mínima, não mede de novo.
    rodou.clear()
    reavaliador.pedir()
    assert not rodou.wait(0.3)
    assert roteador.modelos == ["a"]

    # Depois da espera mínima, mede de novo.
    tempo[0] += 301.0
    reavaliador.pedir()
    assert rodou.wait(5)
    assert roteador.modelos == ["a", "b"]

    reavaliador.parar()
    fio.join(5)
    assert not fio.is_alive()


class NuvemQueFalha:
    def __init__(self) -> None:
        self.modelos: list[str] = []

    def generate(self, messages: Any, *, model: str, **_kw: Any) -> dict[str, Any]:
        self.modelos.append(model)
        raise RuntimeError("404 modelo aposentado")

    def list_models(self) -> list[str]:
        return ["gemini-2.5-pro"]


def test_falha_da_nuvem_avisa_quem_escolhe_o_modelo() -> None:
    avisos: list[int] = []
    roteador = RoteadorMotores(
        NuvemQueFalha(),  # type: ignore[arg-type]
        None,
        modelo_local="m",
        sonda=lambda: True,
        modelo_nuvem="gemini-flash-latest",
        ao_falhar_nuvem=lambda: avisos.append(1),
    )

    with pytest.raises(RuntimeError):
        roteador.generate([], model="gemini-flash-latest")

    assert avisos == [1]


def test_troca_de_modelo_traduz_o_nome_antigo_e_anuncia_o_novo_na_frente() -> None:
    nuvem = NuvemQueFalha()
    roteador = RoteadorMotores(
        nuvem,  # type: ignore[arg-type]
        None,
        modelo_local="m",
        sonda=lambda: True,
        modelo_nuvem="gemini-flash-latest",
    )

    roteador.definir_modelo_nuvem("gemini-3.8-flash")
    with pytest.raises(RuntimeError):
        roteador.generate([], model="gemini-flash-latest")  # tela aberta com o nome antigo
    with pytest.raises(RuntimeError):
        roteador.generate([], model="gemini-2.5-pro")  # escolha deliberada: não é traduzida

    assert nuvem.modelos == ["gemini-3.8-flash", "gemini-2.5-pro"]
    assert roteador.list_models()[0] == "gemini-3.8-flash"


def test_ciclo_sobrevive_a_erro_ao_escolher() -> None:
    chamadas: list[int] = []

    def escolher(_motor: Any) -> Escolha | None:
        chamadas.append(1)
        if len(chamadas) == 1:
            raise TypeError("API devolveu algo inesperado")
        return Escolha("gemini-3.8-flash", {})

    roteador = RoteadorFalso()
    reavaliador = Reavaliador(
        roteador,
        MotorQueResponde(),  # type: ignore[arg-type]
        escolher=escolher,
        intervalo=0.01,
    )
    fio = reavaliador.iniciar()
    for _ in range(200):
        if roteador.modelos:
            break
        threading.Event().wait(0.01)
    # Espera o fio terminar: com intervalo de 0,01 s o ciclo pode rodar de novo antes de parar,
    # então o modelo pode ser aplicado mais de uma vez (o que importa é o primeiro erro não matar).
    reavaliador.parar()
    fio.join(timeout=5)

    assert not fio.is_alive()
    assert len(chamadas) >= 2
    assert roteador.modelos and set(roteador.modelos) == {"gemini-3.8-flash"}


@respx.mock
def test_descoberta_aceita_models_nulo() -> None:
    respx.get(URL_MODELOS).mock(return_value=httpx.Response(200, json={"models": None}))
    assert descobrir_candidatos("chave") == list(MODELOS_GEMINI)
