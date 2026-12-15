"""Testes de fumaça: o app sobe com motor falso e responde no chat, sem Gemini real."""

import os
import socket
import threading
import time
from collections.abc import AsyncIterator, Sequence
from pathlib import Path
from typing import Any

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient
from openjarvis.core.types import Message
from openjarvis.engine._stubs import InferenceEngine

import alfred.app as alfred_app
from alfred.app import HOST, construir_app, main
from alfred.extensions import registrar_extensoes

_CHAVE_ORIGINAL = os.environ.get("GEMINI_API_KEY")
MODELO = "gemini-2.5-flash"
RESPOSTA = "Olá, sou o Alfred."


class MotorFalso(InferenceEngine):
    """Motor de teste: devolve sempre a mesma resposta, sem rede."""

    engine_id = "falso"

    def generate(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return {
            "content": RESPOSTA,
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            "model": model,
            "finish_reason": "stop",
        }

    async def stream(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        yield RESPOSTA

    def list_models(self) -> list[str]:
        return [MODELO]

    def health(self) -> bool:
        return True


def _porta_livre() -> int:
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        return int(sock.getsockname()[1])


def test_chat_responde_com_motor_falso() -> None:
    app = construir_app(motor=MotorFalso(), modelo=MODELO)
    cliente = TestClient(app)

    resposta = cliente.post(
        "/v1/chat/completions",
        json={"model": MODELO, "messages": [{"role": "user", "content": "Oi"}]},
    )

    assert resposta.status_code == 200
    assert resposta.json()["choices"][0]["message"]["content"] == RESPOSTA


def test_servidor_sobe_em_loopback() -> None:
    porta = _porta_livre()
    servidor = uvicorn.Server(
        uvicorn.Config(
            construir_app(motor=MotorFalso(), modelo=MODELO),
            host=HOST,
            port=porta,
            log_level="warning",
        )
    )
    thread = threading.Thread(target=servidor.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if servidor.started:
                break
            time.sleep(0.05)
        assert servidor.started

        resposta = httpx.post(
            f"http://{HOST}:{porta}/v1/chat/completions",
            json={"model": MODELO, "messages": [{"role": "user", "content": "Oi"}]},
        )
        assert resposta.status_code == 200
    finally:
        servidor.should_exit = True
        thread.join(timeout=10)


def test_interface_estatica_e_servida(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<html><body>Alfred</body></html>", encoding="utf-8")
    app = construir_app(motor=MotorFalso(), modelo=MODELO, pasta_interface=tmp_path)

    resposta = TestClient(app).get("/")

    assert resposta.status_code == 200
    assert "Alfred" in resposta.text


def test_sem_pasta_de_interface_nao_monta_nada() -> None:
    app = construir_app(motor=MotorFalso(), modelo=MODELO, pasta_interface=None)
    assert TestClient(app).get("/").status_code == 404


def test_registrar_extensoes_e_idempotente() -> None:
    assert registrar_extensoes() == ("foundry", "outlook_web", "teams_web")
    assert registrar_extensoes() == ("foundry", "outlook_web", "teams_web")


def test_main_sobe_sem_chave_e_avisa_em_portugues(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(alfred_app, "pasta_dados", lambda: tmp_path)
    iniciados: dict[str, Any] = {}
    monkeypatch.setattr(alfred_app.threading, "Timer", _TimerFalso)
    monkeypatch.setattr(alfred_app.uvicorn.Server, "run", lambda self: iniciados.update(ok=True))

    main()

    assert iniciados == {"ok": True}
    saida = capsys.readouterr().out
    assert "GEMINI_API_KEY" in saida
    assert "Foundry Local" in saida
    assert "GEMINI_API_KEY" not in os.environ


def test_main_sem_chave_tambem_nao_deixa_a_variavel_no_ambiente(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.delenv("GEMINI_API_KEY")
    monkeypatch.setattr(alfred_app, "pasta_dados", lambda: tmp_path)
    monkeypatch.setattr(alfred_app.threading, "Timer", _TimerFalso)
    monkeypatch.setattr(alfred_app.uvicorn.Server, "run", lambda self: None)

    main()

    assert "GEMINI_API_KEY" not in os.environ


def test_tela_nao_trata_a_chave_guardada_como_variavel_do_usuario(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from alfred.storage.db import abrir, caminho_banco, gravar_setting
    from alfred.storage.migrate import migrar

    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.delenv("GEMINI_API_KEY")
    monkeypatch.setattr(alfred_app, "pasta_dados", lambda: tmp_path)
    conexao = abrir(caminho_banco(tmp_path))
    migrar(conexao)
    gravar_setting(conexao, "GEMINI_API_KEY", "chave-guardada")
    conexao.close()
    monkeypatch.setattr(alfred_app, "escolher_com_descoberta", lambda *_a, **_k: None)
    monkeypatch.setattr(alfred_app.threading, "Timer", _TimerFalso)
    monkeypatch.setattr(alfred_app.uvicorn.Server, "run", lambda self: None)
    recebidos: dict[str, Any] = {}
    original = alfred_app.construir_app

    def espiao(**kwargs: Any) -> Any:
        recebidos.update(kwargs)
        return original(**kwargs)

    monkeypatch.setattr(alfred_app, "construir_app", espiao)

    main()

    assert "GEMINI_API_KEY" not in recebidos["ambiente"]
    with TestClient(original(**{**recebidos})) as cliente:
        chave = cliente.get("/alfred/configuracoes").json()["chave_gemini"]
    assert chave["vem_do_ambiente"] is False
    assert chave["guardada"] is True


def test_main_com_motor_desconhecido_continua_saindo_com_erro(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(alfred_app, "pasta_dados", lambda: tmp_path)
    monkeypatch.setattr(
        alfred_app, "ConfiguracaoAlfred", lambda: type("C", (), {"motor_ativo": "claude"})()
    )

    with pytest.raises(SystemExit) as erro:
        main()

    assert erro.value.code == 1


def test_main_usa_chave_guardada_e_sobe_servidor(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from alfred.storage.db import abrir, caminho_banco, gravar_setting
    from alfred.storage.migrate import migrar

    # `main` grava a chave em os.environ: o setenv antes do delenv faz o monkeypatch restaurar.
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.delenv("GEMINI_API_KEY")
    monkeypatch.setattr(alfred_app, "pasta_dados", lambda: tmp_path)
    conexao = abrir(caminho_banco(tmp_path))
    migrar(conexao)
    gravar_setting(conexao, "GEMINI_API_KEY", "chave-de-teste")
    conexao.close()

    iniciados: dict[str, Any] = {}
    monkeypatch.setattr(alfred_app.threading, "Timer", _TimerFalso)
    monkeypatch.setattr(alfred_app.uvicorn.Server, "run", lambda self: iniciados.update(ok=True))

    main()

    assert iniciados == {"ok": True}
    assert os.environ["GEMINI_API_KEY"] == "chave-de-teste"


class _TimerFalso:
    def __init__(self, *_args: object, **_kwargs: object) -> None:
        pass

    def start(self) -> None:
        pass


def test_endpoint_de_estado_do_motor_usa_o_estado_informado() -> None:
    def estado() -> dict[str, Any]:
        return {"motor": "foundry", "modelo_local": "qwen3-4b", "nuvem_online": False}

    app = construir_app(motor=MotorFalso(), modelo=MODELO, estado_motor=estado)

    assert TestClient(app).get("/alfred/motor").json() == {
        "motor": "foundry",
        "modelo_local": "qwen3-4b",
        "nuvem_online": False,
    }


def test_endpoint_de_estado_sem_roteador_devolve_o_nome_do_motor() -> None:
    app = construir_app(motor=MotorFalso(), modelo=MODELO, nome_motor="nuvem")

    assert TestClient(app).get("/alfred/motor").json()["motor"] == "nuvem"


def test_chave_do_ambiente_nao_vaza_entre_testes() -> None:
    """Roda por último no arquivo: os testes de `main` devem restaurar o ambiente."""
    assert os.environ.get("GEMINI_API_KEY") == _CHAVE_ORIGINAL


def test_app_com_servicos_expoe_chat_e_acoes(tmp_path: Path) -> None:
    """CA-17 (F7-T02): com os serviços montados, o chat e as ações respondem no app."""
    from alfred.servicos import Servicos

    servicos = Servicos(tmp_path)
    app = construir_app(motor=MotorFalso(), modelo=MODELO, servicos=servicos)

    with TestClient(app) as cliente:
        chat = cliente.post("/alfred/chat", json={"mensagens": [{"papel": "user", "texto": "Oi"}]})
        acoes = cliente.get("/alfred/acoes")
        automacoes = cliente.get("/alfred/automacoes")

    assert chat.status_code == 200
    assert "texto" in chat.json() and chat.json()["acoes_pendentes"] == []
    assert acoes.status_code == 200 and acoes.json() == {"acoes": []}
    assert automacoes.status_code == 200
    lista = automacoes.json()
    assert lista["automacoes"] == [] and "briefing_diario" in lista["funcoes"]
