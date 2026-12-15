"""Portão de ponta a ponta (FU-T01): abre a interface compilada num navegador de verdade.

Sobe o servidor do Alfred com motor falso e um diretório de dados temporário, abre a tela no
Chromium (Playwright) e confere o que o usuário veria. Sem a interface compilada
(`npm --prefix frontend run build`) ou sem o Chromium, o teste é pulado.
"""

import os
import socket
import sys
import threading
import time
from collections.abc import AsyncIterator, Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest
import uvicorn
from openjarvis.core.types import Message
from openjarvis.engine._stubs import InferenceEngine

from alfred.app import HOST, construir_app
from alfred.configuracoes import LoginM365
from alfred.servicos import Servicos

RAIZ = Path(__file__).resolve().parents[2]
INTERFACE = RAIZ / "frontend" / "dist"
MODELO = "gemini-flash-latest"

pytestmark = [
    pytest.mark.skipif(
        not (INTERFACE / "index.html").exists(),
        reason="Interface não compilada: rode npm --prefix frontend run build.",
    ),
    # No Windows a tela consulta /alfred/voz/disponivel, que chama a voz real (SAPI, via COM); no
    # runner do CI isso derrubou o Python com violação de acesso. O app no Windows já é aberto de
    # verdade pelo teste do Electron (npm --prefix desktop run e2e).
    pytest.mark.skipif(
        sys.platform == "win32", reason="Cobertura do Windows: teste do Electron (desktop)."
    ),
]


class PerfilFalso:
    """Substitui o perfil do navegador: o login do Microsoft 365 nunca abre janela nos testes."""

    async def login_assistido(self, url: str, **_: Any) -> None:
        return None


class MotorFalso(InferenceEngine):
    engine_id = "falso"

    def generate(self, messages: Sequence[Message], *, model: str, **kwargs: Any) -> dict[str, Any]:
        return {
            "content": "ok",
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            "model": model,
            "finish_reason": "stop",
        }

    async def stream(
        self, messages: Sequence[Message], *, model: str, **kwargs: Any
    ) -> AsyncIterator[str]:
        yield "ok"

    def list_models(self) -> list[str]:
        return [MODELO]

    def health(self) -> bool:
        return True


def _porta_livre() -> int:
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        return int(sock.getsockname()[1])


@pytest.fixture
def endereco(tmp_path: Path) -> Iterator[str]:
    """Servidor real, sem chave do Gemini e com dados num diretório temporário."""
    app = construir_app(
        motor=MotorFalso(),
        modelo=MODELO,
        pasta_interface=INTERFACE,
        servicos=Servicos(tmp_path),
        abrir_banco=Servicos(tmp_path).abrir_conexao,
        login_m365=LoginM365(PerfilFalso()),  # type: ignore[arg-type]
        ambiente={},
    )
    porta = _porta_livre()
    servidor = uvicorn.Server(uvicorn.Config(app, host=HOST, port=porta, log_level="warning"))
    thread = threading.Thread(target=servidor.run, daemon=True)
    thread.start()
    for _ in range(100):
        if servidor.started:
            break
        time.sleep(0.05)
    assert servidor.started
    try:
        yield f"http://{HOST}:{porta}"
    finally:
        servidor.should_exit = True
        thread.join(timeout=10)


@pytest.fixture
def pagina(endereco: str) -> Iterator[Any]:
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as p:
        try:
            # ALFRED_CHROMIUM: Chromium já instalado (útil se o Playwright do projeto pede outro
            # build). Sem ela, usa o que `playwright install` baixou.
            navegador = p.chromium.launch(executable_path=os.environ.get("ALFRED_CHROMIUM") or None)
        except Exception as erro:  # Chromium não instalado neste computador
            pytest.skip(f"Chromium do Playwright indisponível: {erro}")
        contexto = navegador.new_context(viewport={"width": 1280, "height": 800})
        pag = contexto.new_page()
        pag.goto(endereco + "/")
        yield pag
        navegador.close()


def _texto(pagina: Any) -> str:
    return str(pagina.inner_text("body"))


def test_conecta_sem_banner_e_sem_painel_de_economia(pagina: Any) -> None:
    pagina.wait_for_selector("text=Alfred", timeout=15000)
    pagina.wait_for_timeout(1500)
    corpo = _texto(pagina)
    assert "O Alfred não está rodando" not in corpo, "banner de conexão apareceu"
    assert "Comparativo de custo" not in corpo
    assert "Não foi possível conectar" not in corpo


def test_sem_chave_o_chat_guia_ate_as_configuracoes(pagina: Any) -> None:
    pagina.wait_for_selector("text=Falta a chave do Gemini", timeout=15000)
    pagina.get_by_role("button", name="Colocar a chave").click()
    pagina.wait_for_selector("text=Configurações do Alfred", timeout=15000)
    assert pagina.get_by_label("Chave do Gemini").count() >= 1


def test_avatar_desenha_pixels(pagina: Any) -> None:
    pagina.wait_for_selector("canvas", timeout=15000)
    pagina.wait_for_timeout(1500)
    pintados = pagina.evaluate(
        """() => {
          const c = document.querySelector('canvas');
          const dados = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
          let n = 0;
          for (let i = 3; i < dados.length; i += 4) if (dados[i] > 0) n++;
          return n;
        }"""
    )
    assert pintados > 100, "o avatar não desenhou nada no canvas"
