"""Testes de `main()` (F7-T01): a configuração salva vale ao iniciar, com Foundry como padrão.

Nenhum teste sobe servidor nem abre navegador: `uvicorn` e o timer são falsos.
"""

import logging
from pathlib import Path
from typing import Any

import pytest

from alfred import app as alfred_app
from alfred.app import FiltroAcessosRepetidos
from alfred.engines.router import RoteadorMotores
from alfred.storage.db import abrir, caminho_banco, gravar_setting
from alfred.storage.migrate import migrar


class _TimerFalso:
    criados = 0

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        type(self).criados += 1

    def start(self) -> None:
        pass


def _preparar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ajustes: dict[str, str]
) -> dict[str, Any]:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setattr(alfred_app, "pasta_dados", lambda: tmp_path)
    conexao = abrir(caminho_banco(tmp_path))
    migrar(conexao)
    for chave, valor in ajustes.items():
        gravar_setting(conexao, chave, valor)
    conexao.close()
    monkeypatch.setattr(alfred_app.threading, "Timer", _TimerFalso)
    monkeypatch.setattr(alfred_app.uvicorn.Server, "run", lambda self: None)
    # Sem rede: a escolha do modelo mais rápido não mede nada nos testes.
    monkeypatch.setattr(alfred_app, "escolher_com_descoberta", lambda *_a, **_k: None)
    recebidos: dict[str, Any] = {}
    original = alfred_app.construir_app

    def espiao(**kwargs: Any) -> Any:
        recebidos.update(kwargs)
        return original(**kwargs)

    monkeypatch.setattr(alfred_app, "construir_app", espiao)
    return recebidos


def test_main_usa_configuracao_salva(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    recebidos = _preparar(
        tmp_path,
        monkeypatch,
        {"motor_ativo": "foundry", "integracao.outlook_web": "1"},
    )

    alfred_app.main()

    assert recebidos["nome_motor"] == "foundry"
    assert isinstance(recebidos["motor"], RoteadorMotores)
    servicos = recebidos["servicos"]
    assert servicos.integracao_ligada("outlook_web") is True
    assert servicos.integracao_ligada("teams_web") is False


def test_sem_configuracao_o_padrao_e_o_gemini(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    recebidos = _preparar(tmp_path, monkeypatch, {})

    alfred_app.main()

    assert recebidos["nome_motor"] == "gemini"
    assert recebidos["servicos"].integracao_ligada("outlook_web") is False


def test_motor_gemini_salvo_vira_o_principal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "chave-falsa-de-teste")
    recebidos = _preparar(tmp_path, monkeypatch, {"motor_ativo": "gemini"})

    alfred_app.main()

    assert recebidos["nome_motor"] == "gemini"
    assert recebidos["modelo"] == "gemini-flash-lite-latest"


def test_sem_motor_vira_503_com_mensagem_em_ptbr() -> None:
    from fastapi.testclient import TestClient

    from alfred.engines.router import MENSAGEM_SEM_MOTOR, ErroSemMotor

    class _Quebrado:
        def stream(self, *args: Any, **kwargs: Any) -> Any:
            raise ErroSemMotor(MENSAGEM_SEM_MOTOR)

        def generate(self, *args: Any, **kwargs: Any) -> Any:
            raise ErroSemMotor(MENSAGEM_SEM_MOTOR)

        def list_models(self) -> list[str]:
            return ["m"]

        def health(self) -> bool:
            return False

    app = alfred_app.construir_app(motor=_Quebrado(), modelo="m")  # type: ignore[arg-type]

    @app.get("/_sem_motor")
    def _rota() -> None:  # rota de teste que dispara o erro como o chat dispara
        raise ErroSemMotor(MENSAGEM_SEM_MOTOR)

    resposta = TestClient(app, raise_server_exceptions=False).get("/_sem_motor")

    assert resposta.status_code == 503
    assert resposta.json() == {"detail": MENSAGEM_SEM_MOTOR}


def test_health_responde_200_mesmo_com_o_motor_fora() -> None:
    """Sem internet e sem Foundry o servidor segue vivo: o Electron só abre a janela com 200."""
    from fastapi.testclient import TestClient

    class _Fora:
        def list_models(self) -> list[str]:
            return ["m"]

        def health(self) -> bool:
            return False

    app = alfred_app.construir_app(motor=_Fora(), modelo="m")  # type: ignore[arg-type]

    resposta = TestClient(app, base_url="http://127.0.0.1:8765").get("/health")

    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}
    assert [r for r in app.router.routes if getattr(r, "path", None) == "/health"] != []


@pytest.mark.parametrize(("valor", "abre"), [(None, 1), ("0", 1), ("1", 0)])
def test_navegador_so_abre_sem_a_variavel_do_aplicativo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, valor: str | None, abre: int
) -> None:
    _preparar(tmp_path, monkeypatch, {})
    _TimerFalso.criados = 0
    if valor is None:
        monkeypatch.delenv(alfred_app.VARIAVEL_SEM_NAVEGADOR, raising=False)
    else:
        monkeypatch.setenv(alfred_app.VARIAVEL_SEM_NAVEGADOR, valor)

    alfred_app.main()

    assert _TimerFalso.criados == abre


def _registro_de_acesso(caminho: str, status: int, metodo: str = "GET") -> logging.LogRecord:
    return logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        __file__,
        0,
        '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1:1", metodo, caminho, "1.1", status),
        None,
    )


def test_filtro_tira_so_a_consulta_frequente_que_deu_certo() -> None:
    filtro = FiltroAcessosRepetidos()

    assert not filtro.filter(_registro_de_acesso("/alfred/telemetria", 200))
    assert not filtro.filter(_registro_de_acesso("/health", 200))
    assert filtro.filter(_registro_de_acesso("/alfred/telemetria", 500))
    assert filtro.filter(_registro_de_acesso("/alfred/chat", 200, "POST"))
    assert filtro.filter(_registro_de_acesso("/alfred/chat", 502, "POST"))
    assert filtro.filter(_registro_de_acesso("/v1/managed-agents", 404))


def test_recarregar_uma_rota_da_tela_serve_a_interface_e_o_resto_segue_dando_404(
    tmp_path: Path,
) -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from alfred.app import InterfaceComRotas

    (tmp_path / "index.html").write_text("<html>tela do alfred</html>")
    (tmp_path / "app.js").write_text("codigo")
    app = FastAPI()
    app.mount("/", InterfaceComRotas(directory=tmp_path, html=True), name="interface")
    cliente = TestClient(app)

    rota_da_tela = cliente.get("/whatsapp")
    assert rota_da_tela.status_code == 200
    assert "tela do alfred" in rota_da_tela.text
    assert cliente.get("/app.js").text == "codigo"
    assert cliente.get("/sumiu.js").status_code == 404
    assert cliente.get("/alfred/rota-que-nao-existe").status_code == 404
    assert cliente.get("/v1/rota-que-nao-existe").status_code == 404


def test_rotas_da_api_com_barra_invertida_do_windows_tambem_dao_404(tmp_path: Path) -> None:
    import asyncio

    from starlette.exceptions import HTTPException as StarletteHTTPException

    from alfred.app import InterfaceComRotas

    (tmp_path / "index.html").write_text("<html>tela</html>")
    interface = InterfaceComRotas(directory=tmp_path, html=True)
    escopo = {"type": "http", "method": "GET", "headers": []}

    with pytest.raises(StarletteHTTPException) as erro:
        asyncio.run(interface.get_response("alfred\\rota-que-nao-existe", escopo))

    assert erro.value.status_code == 404


def test_politica_de_seguranca_deixa_imagem_e_fonte_embutidas_mas_nao_script() -> None:
    from fastapi.testclient import TestClient

    class _Motor:
        engine_id = "falso"

        def list_models(self) -> list[str]:
            return ["m"]

        def health(self) -> bool:
            return True

    app = alfred_app.construir_app(motor=_Motor(), modelo="m")  # type: ignore[arg-type]

    politica = TestClient(app).get("/health").headers["content-security-policy"]

    assert "img-src 'self' data: blob:" in politica
    assert "font-src 'self' data:" in politica
    assert "script-src" not in politica
    assert "default-src 'self'" in politica


def test_lista_de_agentes_gerenciados_responde_vazia_em_vez_de_404() -> None:
    from fastapi.testclient import TestClient

    class _Motor:
        engine_id = "falso"

        def list_models(self) -> list[str]:
            return ["m"]

        def health(self) -> bool:
            return True

    app = alfred_app.construir_app(motor=_Motor(), modelo="m")  # type: ignore[arg-type]

    resposta = TestClient(app).get("/v1/managed-agents")

    assert resposta.status_code == 200
    assert resposta.json() == {"agents": []}
