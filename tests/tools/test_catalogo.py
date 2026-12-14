"""Catálogo de ferramentas: integração desligada não toca no navegador nem na pasta (F7-T02)."""

from pathlib import Path
from typing import Any

import pytest

from alfred.servicos import Servicos
from alfred.storage.db import abrir, caminho_banco, gravar_setting
from alfred.storage.migrate import migrar
from alfred.tools.catalogo import (
    INTEGRACAO_EMAIL,
    criar_catalogo,
)
from alfred.tools.comum import ErroIntegracaoDesligada
from alfred.tools.documents import NOME_FERRAMENTA as NOME_RELATORIO
from alfred.tools.email_reply import NOME_FERRAMENTA as NOME_EMAIL
from alfred.tools.open_claude import NOME_FERRAMENTA as NOME_ABRIR


def _banco(pasta: Path, ajustes: dict[str, str] | None = None) -> None:
    conexao = abrir(caminho_banco(pasta))
    migrar(conexao)
    for chave, valor in (ajustes or {}).items():
        gravar_setting(conexao, chave, valor)
    conexao.close()


def _servicos_com_navegador_espiado(pasta: Path) -> tuple[Servicos, list[Any]]:
    usado: list[Any] = []
    servicos = Servicos(
        pasta,
        fabricas={"perfil": lambda: usado.append("perfil") or object()},
    )
    return servicos, usado


def test_catalogo_tem_as_ferramentas_de_escrita_e_de_leitura(tmp_path: Path) -> None:
    _banco(tmp_path)
    servicos, _ = _servicos_com_navegador_espiado(tmp_path)

    catalogo = criar_catalogo(servicos, abrir_url=lambda url: True)

    assert {NOME_EMAIL, NOME_RELATORIO, NOME_ABRIR} <= set(catalogo)
    assert {"resumir_emails", "agenda_do_dia", "resumir_teams", "resumir_reuniao"} <= set(catalogo)


def test_integracao_desligada_nao_toca_no_navegador(tmp_path: Path) -> None:
    _banco(tmp_path)
    servicos, usado = _servicos_com_navegador_espiado(tmp_path)
    ferramenta = criar_catalogo(servicos)[NOME_EMAIL]

    with pytest.raises(ErroIntegracaoDesligada, match="outlook_web"):
        ferramenta.executor({"id": "m1", "texto": "oi"})
    assert "A integração" in ferramenta.descrever({"id": "m1", "texto": "oi"})
    assert usado == []


def test_integracao_ligada_na_hora_libera_a_ferramenta(tmp_path: Path) -> None:
    _banco(tmp_path)
    servicos, _ = _servicos_com_navegador_espiado(tmp_path)
    ferramenta = criar_catalogo(servicos)[NOME_EMAIL]
    conexao = abrir(caminho_banco(tmp_path))
    gravar_setting(conexao, f"integracao.{INTEGRACAO_EMAIL}", "1")
    conexao.close()

    # Ligada agora: a checagem passa e a ferramenta tenta o conector (que aqui é falso e falha).
    with pytest.raises(Exception) as erro:
        ferramenta.executor({"id": "m1", "texto": "oi"})
    assert not isinstance(erro.value, ErroIntegracaoDesligada)


def test_relatorio_sem_pasta_explica_o_que_falta(tmp_path: Path) -> None:
    _banco(tmp_path, {"integracao.onedrive_folder": "1"})
    servicos, _ = _servicos_com_navegador_espiado(tmp_path)
    ferramenta = criar_catalogo(servicos)[NOME_RELATORIO]

    assert "OneDrive" in ferramenta.descrever({"modelo": "a.docx", "destino": "b.docx"})
