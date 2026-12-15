"""Testes de `alfred.servicos`: recursos sob demanda, integração lida na hora e fabricas falsas."""

import threading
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


def test_o_banco_so_e_migrado_na_primeira_conexao(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    chamadas: list[int] = []
    original = migrar

    def contando(conexao: Any, alvo: int | None = None) -> list[int]:
        chamadas.append(1)
        return original(conexao, alvo)

    monkeypatch.setattr("alfred.servicos.migrar", contando)
    servicos = Servicos(tmp_path)

    for _ in range(3):
        conexao = servicos.abrir_conexao()
        assert conexao.execute("SELECT COUNT(*) FROM settings").fetchone() == (0,)
        conexao.close()

    assert len(chamadas) == 1


def test_banco_apagado_e_migrado_de_novo(tmp_path: Path) -> None:
    servicos = Servicos(tmp_path)
    servicos.abrir_conexao().close()
    caminho_banco(tmp_path).unlink()

    conexao = servicos.abrir_conexao()

    assert conexao.execute("SELECT COUNT(*) FROM settings").fetchone() == (0,)
    conexao.close()


def test_primeiras_conexoes_ao_mesmo_tempo_nao_disputam_a_migracao(tmp_path: Path) -> None:
    servicos = Servicos(tmp_path)
    erros: list[BaseException] = []
    pronto = threading.Barrier(8)

    def abrir_e_ler() -> None:
        try:
            pronto.wait(timeout=5)
            conexao = servicos.abrir_conexao()
            try:
                conexao.execute("SELECT COUNT(*) FROM settings").fetchone()
            finally:
                conexao.close()
        except BaseException as erro:
            erros.append(erro)

    fios = [threading.Thread(target=abrir_e_ler) for _ in range(8)]
    for fio in fios:
        fio.start()
    for fio in fios:
        fio.join(timeout=20)

    assert erros == []


class _CanalQueTerminaEmErro:
    """Imita o canal do OpenJarvis: `connect()` não levanta, só marca o status como erro."""

    def __init__(self) -> None:
        self.conectou = False

    def connect(self) -> None:
        self.conectou = True

    def status(self) -> Any:
        class _Status:
            value = "error"

        return _Status()

    def on_message(self, _handler: Any) -> None:
        return None

    def disconnect(self) -> None:
        return None


def test_ponte_do_whatsapp_em_erro_sem_excecao_aparece_para_o_usuario(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from alfred.servicos import MENSAGEM_WHATSAPP_SEM_NODE

    _banco(tmp_path, {"integracao.whatsapp_baileys": "1"})
    monkeypatch.setattr("alfred.servicos.shutil.which", lambda _nome: None)
    canal = _CanalQueTerminaEmErro()
    servicos = Servicos(tmp_path, fabricas={"whatsapp": lambda: canal})
    monkeypatch.setattr("alfred.servicos.ligar_ao_canal", lambda *a, **k: None)

    servicos.sincronizar_whatsapp()

    assert canal.conectou
    assert servicos.erro_whatsapp() == MENSAGEM_WHATSAPP_SEM_NODE


def test_ponte_do_whatsapp_em_erro_com_node_usa_a_mensagem_generica(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from alfred.servicos import MENSAGEM_WHATSAPP_NAO_SUBIU

    _banco(tmp_path, {"integracao.whatsapp_baileys": "1"})
    monkeypatch.setattr("alfred.servicos.shutil.which", lambda _nome: "C:/node/node.exe")
    servicos = Servicos(tmp_path, fabricas={"whatsapp": lambda: _CanalQueTerminaEmErro()})
    monkeypatch.setattr("alfred.servicos.ligar_ao_canal", lambda *a, **k: None)

    servicos.sincronizar_whatsapp()

    assert servicos.erro_whatsapp() == MENSAGEM_WHATSAPP_NAO_SUBIU
