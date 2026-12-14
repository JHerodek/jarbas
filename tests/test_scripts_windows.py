"""Conferências de texto dos scripts do Windows (não rodam aqui: o contêiner é Linux).

A execução de verdade é o passo manual da spec `specs/bandeja/spec.md` (CA-4).
"""

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _ler(caminho: str) -> str:
    return (RAIZ / caminho).read_text(encoding="utf-8-sig")


def test_install_cria_o_atalho_de_inicio_automatico_minimizado() -> None:
    texto = _ler("scripts/install.ps1")

    assert "GetFolderPath('Startup')" in texto
    assert "' -Minimizado'" in texto
    assert "-STA" in texto


def test_desinstalador_remove_o_atalho_de_inicio_automatico() -> None:
    assert "{userstartup}\\Alfred.lnk" in _ler("installer/alfred.iss")


def test_start_deixa_o_navegador_para_a_bandeja_e_usa_sta() -> None:
    texto = _ler("scripts/start.ps1")

    assert "param(" in texto and "[switch]$Minimizado" in texto
    assert "ALFRED_SEM_NAVEGADOR" in texto
    assert "NotifyIcon" in texto
    assert "GetApartmentState" in texto


def test_start_tem_os_itens_de_menu_da_spec() -> None:
    texto = _ler("scripts/start.ps1")

    for item in ("Abrir o Alfred", "Ver o registro", "Sair"):
        assert f"'{item}'" in texto
