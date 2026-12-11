"""AC001: ferramenta marcada 'confirma' só executa depois de a tela devolver True."""

import asyncio
from typing import Any

import pytest

from jarbas.tools.registry import ToolError, ToolRegistry


def _registry(log: list[str]) -> ToolRegistry:
    registry = ToolRegistry()

    @registry.register("Ação que pede confirmação.", confirms=True)
    def enviar(texto: str) -> str:
        log.append(texto)
        return f"enviado: {texto}"

    @registry.register("Leitura sem confirmação.")
    def ler(texto: str) -> str:
        return texto

    return registry


def _confirm_answering(answer: bool, asked: list[tuple[str, dict[str, Any]]]) -> Any:
    async def confirm(name: str, args: dict[str, Any]) -> bool:
        asked.append((name, args))
        return answer

    return confirm


def test_confirmada_roda_quando_a_tela_diz_sim() -> None:
    log: list[str] = []
    asked: list[tuple[str, dict[str, Any]]] = []
    registry = _registry(log)
    registry.set_confirmation(_confirm_answering(True, asked), timeout_seconds=5)

    result = asyncio.run(registry.acall("enviar", {"texto": "oi"}))

    assert result == "enviado: oi"
    assert log == ["oi"]
    assert asked == [("enviar", {"texto": "oi"})]


def test_confirmada_nao_roda_quando_a_tela_diz_nao() -> None:
    log: list[str] = []
    registry = _registry(log)
    registry.set_confirmation(_confirm_answering(False, []), timeout_seconds=5)

    with pytest.raises(ToolError, match="recusada"):
        asyncio.run(registry.acall("enviar", {"texto": "oi"}))
    assert log == []


def test_confirmada_sem_confirmacao_configurada_nao_roda() -> None:
    log: list[str] = []
    registry = _registry(log)

    with pytest.raises(ToolError, match="indisponível"):
        asyncio.run(registry.acall("enviar", {"texto": "oi"}))
    assert log == []


def test_confirmada_sem_resposta_no_tempo_limite_nao_roda() -> None:
    log: list[str] = []
    registry = _registry(log)

    async def nunca_responde(name: str, args: dict[str, Any]) -> bool:
        await asyncio.sleep(10)
        return True

    registry.set_confirmation(nunca_responde, timeout_seconds=0.01)

    with pytest.raises(ToolError, match="cancelada"):
        asyncio.run(registry.acall("enviar", {"texto": "oi"}))
    assert log == []


def test_chamada_sincrona_nao_executa_ferramenta_confirmada() -> None:
    log: list[str] = []
    registry = _registry(log)
    registry.set_confirmation(_confirm_answering(True, []), timeout_seconds=5)

    with pytest.raises(ToolError, match="confirmação"):
        registry.call("enviar", {"texto": "oi"})
    assert log == []


def test_ferramenta_sem_confirmacao_roda_direto() -> None:
    registry = _registry([])

    assert asyncio.run(registry.acall("ler", {"texto": "x"})) == "x"
    assert registry.call("ler", {"texto": "y"}) == "y"


def test_recusa_nao_avisa_os_ouvintes() -> None:
    registry = _registry([])
    avisos: list[tuple[str, bool]] = []
    registry.add_listener(lambda name, ok: avisos.append((name, ok)))
    registry.set_confirmation(_confirm_answering(False, []), timeout_seconds=5)

    with pytest.raises(ToolError):
        asyncio.run(registry.acall("enviar", {"texto": "oi"}))
    assert avisos == []


def test_confirmacao_aprovada_avisa_os_ouvintes_com_sucesso() -> None:
    registry = _registry([])
    avisos: list[tuple[str, bool]] = []
    registry.add_listener(lambda name, ok: avisos.append((name, ok)))
    registry.set_confirmation(_confirm_answering(True, []), timeout_seconds=5)

    asyncio.run(registry.acall("enviar", {"texto": "oi"}))
    assert avisos == [("enviar", True)]


def test_argumentos_invalidos_sao_recusados_antes_da_confirmacao() -> None:
    asked: list[tuple[str, dict[str, Any]]] = []
    registry = _registry([])
    registry.set_confirmation(_confirm_answering(True, asked), timeout_seconds=5)

    with pytest.raises(ToolError, match="esperado string"):
        asyncio.run(registry.acall("enviar", {"texto": 3}))
    assert asked == []


def test_detalhe_da_confirmacao_vem_do_describe_e_nao_da_chamada() -> None:
    import asyncio

    registro = ToolRegistry()
    executou: list[str] = []

    def envia(destino: str) -> str:
        executou.append(destino)
        return "ok"

    registro.add(
        envia,
        "Envia.",
        confirms=True,
        describe=lambda destino: f"Para {destino.upper()}",
    )
    vistos: list[dict[str, object]] = []

    async def confirma(_nome: str, args: dict[str, object]) -> bool:
        vistos.append(args)
        return True

    registro.set_confirmation(confirma, timeout_seconds=1)
    asyncio.run(registro.acall("envia", {"destino": "ana"}))
    assert vistos == [{"destino": "ana", "detalhe": "Para ANA"}]
    assert executou == ["ana"]  # a chamada real não recebeu o detalhe


def test_requires_confirmation_informa_so_as_que_pedem() -> None:
    registro = ToolRegistry()
    registro.add(lambda: "x", "Sem confirmação.", name="direto")
    registro.add(lambda: "y", "Com confirmação.", name="pede", confirms=True)
    assert registro.requires_confirmation("pede") is True
    assert registro.requires_confirmation("direto") is False
    assert registro.requires_confirmation("nao_existe") is False
