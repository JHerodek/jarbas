"""Testes de `alfred.servicos`: recursos sob demanda, integração lida na hora e fabricas falsas."""

from pathlib import Path
from typing import Any

import pytest

from alfred.connectors.onedrive_folder import PastaOneDrive
from alfred.servicos import Servicos
from alfred.storage.db import abrir, caminho_banco, gravar_setting
from alfred.storage.migrate import migrar


def _banco(pasta: Path, ajustes: dict[str, str] | None = None) -> None:
    conexao = abrir(caminho_banco(pasta))
    migrar(conexao)
    for chave, valor in (ajustes or {}).items():
        gravar_setting(conexao, chave, valor)
    conexao.close()


def test_integracao_ligada_le_o_banco_a_cada_chamada(tmp_path: Path) -> None:
    _banco(tmp_path)
    servicos = Servicos(tmp_path)
    assert servicos.integracao_ligada("outlook_web") is False

    conexao = abrir(caminho_banco(tmp_path))
    gravar_setting(conexao, "integracao.outlook_web", "1")
    conexao.close()

    assert servicos.integracao_ligada("outlook_web") is True


def test_integracao_desconhecida_e_recusada(tmp_path: Path) -> None:
    _banco(tmp_path)
    with pytest.raises(ValueError, match="desconhecida"):
        Servicos(tmp_path).integracao_ligada("inexistente")


def test_pasta_onedrive_vem_da_configuracao(tmp_path: Path) -> None:
    pasta_sync = tmp_path / "OneDrive"
    pasta_sync.mkdir()
    _banco(tmp_path, {"pasta_onedrive": str(pasta_sync)})

    pasta = Servicos(tmp_path).pasta_onedrive()

    assert isinstance(pasta, PastaOneDrive)


def test_pasta_onedrive_sem_configuracao_e_none(tmp_path: Path) -> None:
    _banco(tmp_path)
    assert Servicos(tmp_path).pasta_onedrive() is None


def test_navegador_e_um_unico_perfil_para_todos_os_conectores(tmp_path: Path) -> None:
    servicos = Servicos(tmp_path)

    perfil = servicos.perfil_navegador()

    assert servicos.conector_outlook()._perfil is perfil  # type: ignore[attr-defined]
    assert servicos.agenda()._perfil is perfil  # type: ignore[attr-defined]
    assert servicos.teams()._perfil is perfil  # type: ignore[attr-defined]
    assert servicos.transcricoes()._perfil is perfil  # type: ignore[attr-defined]


def test_recurso_pedido_duas_vezes_e_o_mesmo(tmp_path: Path) -> None:
    servicos = Servicos(tmp_path)
    assert servicos.telemetria() is servicos.telemetria()
    assert servicos.portao() is servicos.portao()


def test_fabrica_troca_o_recurso_por_um_falso(tmp_path: Path) -> None:
    falso: Any = object()
    servicos = Servicos(tmp_path, fabricas={"telemetria": lambda: falso})

    assert servicos.telemetria() is falso


def test_fila_usa_o_banco_migrado_e_aceita_pedidos(tmp_path: Path) -> None:
    servicos = Servicos(tmp_path)

    pedido_id = servicos.fila().enfileirar("ler_emails", {"pasta": "Caixa de Entrada"})

    assert pedido_id > 0
    assert len(servicos.fila().pendentes()) == 1


def test_pasta_onedrive_vale_sem_reiniciar(tmp_path: Path) -> None:
    pasta_a = tmp_path / "a"
    pasta_b = tmp_path / "b"
    pasta_a.mkdir()
    pasta_b.mkdir()
    _banco(tmp_path, {"pasta_onedrive": str(pasta_a)})
    servicos = Servicos(tmp_path)
    assert servicos.pasta_onedrive() is not None
    assert servicos.pasta_onedrive().raiz == pasta_a  # type: ignore[union-attr]

    conexao = abrir(caminho_banco(tmp_path))
    gravar_setting(conexao, "pasta_onedrive", str(pasta_b))
    conexao.close()
    assert servicos.pasta_onedrive().raiz == pasta_b  # type: ignore[union-attr]
