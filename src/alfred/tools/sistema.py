"""Ações do computador: bloquear, desligar, encerrar chamada do Teams e abrir programas.

Todo comando é um vetor de argumentos fixo, sem shell e sem texto do usuário. O que o motor ou a
voz informam é só o **nome** de um programa da lista cadastrada. Fora do Windows nada é executado.
"""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from alfred.ambiente import ambiente_sem_segredos
from alfred.programas import Programa, chave_do_nome
from alfred.tools.registry import Ferramenta, TipoFerramenta

NOME_BLOQUEAR = "bloquear_computador"
NOME_DESLIGAR = "desligar_computador"
NOME_CANCELAR_DESLIGAMENTO = "cancelar_desligamento"
NOME_ENCERRAR_CHAMADA_TEAMS = "encerrar_chamada_teams"
NOME_LISTAR_PROGRAMAS = "listar_programas"
NOME_ABRIR_PROGRAMA = "abrir_programa"

SEGUNDOS_PARA_DESLIGAR = 30
COMANDO_BLOQUEAR: tuple[str, ...] = ("rundll32.exe", "user32.dll,LockWorkStation")
COMANDO_DESLIGAR: tuple[str, ...] = ("shutdown", "/s", "/t", str(SEGUNDOS_PARA_DESLIGAR))
COMANDO_CANCELAR_DESLIGAMENTO: tuple[str, ...] = ("shutdown", "/a")

CODIGO_TEAMS_NAO_ACHADO = 3
# Script fixo: nada do usuário entra aqui. Traz a janela do app do Teams para a frente e manda o
# atalho de desligar a chamada (Ctrl+Shift+H).
SCRIPT_ENCERRAR_CHAMADA = (
    "Add-Type -AssemblyName Microsoft.VisualBasic; "
    "Add-Type -AssemblyName System.Windows.Forms; "
    "$p = Get-Process | Where-Object { "
    "($_.ProcessName -eq 'ms-teams' -or $_.ProcessName -eq 'Teams') "
    "-and $_.MainWindowHandle -ne 0 } | Select-Object -First 1; "
    f"if (-not $p) {{ exit {CODIGO_TEAMS_NAO_ACHADO} }}; "
    "[Microsoft.VisualBasic.Interaction]::AppActivate($p.Id); "
    "Start-Sleep -Milliseconds 400; "
    "[System.Windows.Forms.SendKeys]::SendWait('^+h')"
)
COMANDO_ENCERRAR_CHAMADA: tuple[str, ...] = (
    "powershell.exe",
    "-NoProfile",
    "-NonInteractive",
    "-Command",
    SCRIPT_ENCERRAR_CHAMADA,
)

MENSAGEM_SO_WINDOWS = "Esta ação só funciona no Windows."
TIMEOUT_COMANDO_SEGUNDOS = 30.0

Executor = Callable[[Sequence[str]], int]
Lancador = Callable[[str], None]
NoWindows = Callable[[], bool]
ProvedorProgramas = Callable[[], Sequence[Programa]]


def executar_comando(argumentos: Sequence[str]) -> int:
    """Roda o comando fixo, sem shell, e devolve o código de saída."""
    resultado = subprocess.run(  # noqa: S603 - argumentos fixos, sem shell
        list(argumentos),
        capture_output=True,
        text=True,
        timeout=TIMEOUT_COMANDO_SEGUNDOS,
        check=False,
        env=ambiente_sem_segredos(),
    )
    return resultado.returncode


def lancar_programa(caminho: str) -> None:
    """Abre o programa pelo Windows (como um duplo clique). Só existe no Windows."""
    os.startfile(caminho)  # type: ignore[attr-defined,unused-ignore]  # noqa: S606


def _no_windows() -> bool:
    return os.name == "nt"


def _rodar(
    comando: Sequence[str], executar: Executor, no_windows: NoWindows
) -> tuple[int | None, str | None]:
    """(código, None) se rodou; (None, mensagem) se não rodou."""
    if not no_windows():
        return None, MENSAGEM_SO_WINDOWS
    try:
        return executar(comando), None
    except (OSError, subprocess.SubprocessError):
        return None, "Não consegui executar o comando no Windows."


def criar_ferramenta_bloquear(
    executar: Executor = executar_comando, no_windows: NoWindows = _no_windows
) -> Ferramenta:
    def executor(argumentos: Mapping[str, Any]) -> str:
        codigo, erro = _rodar(COMANDO_BLOQUEAR, executar, no_windows)
        if erro is not None:
            return erro
        return "Bloqueei o computador." if codigo == 0 else "Não consegui bloquear o computador."

    return Ferramenta(
        nome=NOME_BLOQUEAR,
        tipo=TipoFerramenta.LOCAL,
        descricao="Bloqueia a tela do computador.",
        executor=executor,
        descrever=lambda argumentos: "Bloquear o computador.",
    )


def criar_ferramenta_desligar(
    executar: Executor = executar_comando, no_windows: NoWindows = _no_windows
) -> Ferramenta:
    def executor(argumentos: Mapping[str, Any]) -> str:
        codigo, erro = _rodar(COMANDO_DESLIGAR, executar, no_windows)
        if erro is not None:
            return erro
        if codigo != 0:
            return "Não consegui agendar o desligamento do computador."
        return (
            f"O computador vai desligar em {SEGUNDOS_PARA_DESLIGAR} segundos. "
            "Para desistir, peça: cancelar o desligamento."
        )

    return Ferramenta(
        nome=NOME_DESLIGAR,
        tipo=TipoFerramenta.EXTERNA,
        descricao="Desliga o computador (com 30 segundos para desistir).",
        executor=executor,
        descrever=lambda argumentos: (
            f"Desligar o computador em {SEGUNDOS_PARA_DESLIGAR} segundos. "
            "Salve o seu trabalho antes."
        ),
    )


def criar_ferramenta_cancelar_desligamento(
    executar: Executor = executar_comando, no_windows: NoWindows = _no_windows
) -> Ferramenta:
    def executor(argumentos: Mapping[str, Any]) -> str:
        codigo, erro = _rodar(COMANDO_CANCELAR_DESLIGAMENTO, executar, no_windows)
        if erro is not None:
            return erro
        return (
            "Cancelei o desligamento."
            if codigo == 0
            else "Não há desligamento agendado para cancelar."
        )

    return Ferramenta(
        nome=NOME_CANCELAR_DESLIGAMENTO,
        tipo=TipoFerramenta.LOCAL,
        descricao="Cancela um desligamento do computador que já foi agendado.",
        executor=executor,
        descrever=lambda argumentos: "Cancelar o desligamento agendado.",
    )


def criar_ferramenta_encerrar_chamada_teams(
    executar: Executor = executar_comando, no_windows: NoWindows = _no_windows
) -> Ferramenta:
    def executor(argumentos: Mapping[str, Any]) -> str:
        codigo, erro = _rodar(COMANDO_ENCERRAR_CHAMADA, executar, no_windows)
        if erro is not None:
            return erro
        if codigo == CODIGO_TEAMS_NAO_ACHADO:
            return "Não encontrei a janela do app do Teams. Abra o Teams no PC e tente de novo."
        if codigo != 0:
            return "Não consegui encerrar a chamada do Teams."
        return "Mandei o comando para encerrar a chamada do Teams."

    return Ferramenta(
        nome=NOME_ENCERRAR_CHAMADA_TEAMS,
        tipo=TipoFerramenta.LOCAL,
        descricao="Encerra a chamada em andamento no app do Teams do computador.",
        executor=executor,
        descrever=lambda argumentos: "Encerrar a chamada do Teams que está em andamento.",
    )


def criar_ferramenta_listar_programas(programas: ProvedorProgramas) -> Ferramenta:
    def executor(argumentos: Mapping[str, Any]) -> str:
        nomes = [p.nome for p in programas()]
        if not nomes:
            return "Não encontrei programas instalados nem cadastrados."
        return "Programas que posso abrir: " + ", ".join(nomes) + "."

    return Ferramenta(
        nome=NOME_LISTAR_PROGRAMAS,
        tipo=TipoFerramenta.LEITURA,
        descricao="Lista os nomes dos programas que o Alfred pode abrir.",
        executor=executor,
        descrever=lambda argumentos: "Listar os programas que posso abrir.",
    )


# Terminais e editores do sistema: abrir um por voz ou por texto lido pelo motor daria um console
# a quem estiver do outro lado (por exemplo, uma instrução escondida num e-mail). Pedem confirmação.
_TERMOS_TERMINAL = frozenset({"powershell", "pwsh", "cmd", "terminal", "regedit", "wsl", "bash"})
_FRASES_TERMINAL = (
    "prompt de comando",
    "command prompt",
    "editor do registro",
    "registry editor",
)


def e_terminal(texto: str) -> bool:
    """O nome (ou o caminho) é de um terminal ou do editor do registro?"""
    minusculo = texto.casefold()
    palavras = set(re.findall(r"[a-z0-9]+", minusculo))
    return bool(palavras & _TERMOS_TERMINAL) or any(f in minusculo for f in _FRASES_TERMINAL)


def criar_ferramenta_abrir_programa(
    programas: ProvedorProgramas,
    lancar: Lancador = lancar_programa,
    no_windows: NoWindows = _no_windows,
) -> Ferramenta:
    def executor(argumentos: Mapping[str, Any]) -> str:
        pedido = argumentos.get("nome")
        if not isinstance(pedido, str) or not pedido.strip():
            return "Diga o nome do programa que devo abrir."
        # Só o nome conta: qualquer outro argumento (caminho, parâmetros) é ignorado.
        lista = list(programas())
        achado = next((p for p in lista if chave_do_nome(p.nome) == chave_do_nome(pedido)), None)
        if achado is None:
            if not lista:
                return "Não encontrei programas instalados nem cadastrados."
            return (
                f"“{pedido.strip()}” não está na lista. Posso abrir: "
                + ", ".join(p.nome for p in lista)
                + "."
            )
        if not no_windows():
            return MENSAGEM_SO_WINDOWS
        try:
            lancar(achado.caminho)
        except OSError:
            return f"Não consegui abrir {achado.nome}. Confira se ele ainda está instalado."
        return f"Abri {achado.nome}."

    def pede_confirmacao(argumentos: Mapping[str, Any]) -> bool:
        pedido = argumentos.get("nome")
        if not isinstance(pedido, str):
            return False
        achado = next(
            (p for p in programas() if chave_do_nome(p.nome) == chave_do_nome(pedido)), None
        )
        # Vale o nome pedido e também o programa que ele resolve (nome e arquivo do atalho).
        return e_terminal(pedido) or (
            achado is not None and (e_terminal(achado.nome) or e_terminal(achado.caminho))
        )

    return Ferramenta(
        nome=NOME_ABRIR_PROGRAMA,
        tipo=TipoFerramenta.LOCAL,
        descricao=(
            "Abre um programa instalado ou cadastrado, pelo nome. Terminais e o editor do "
            "registro pedem confirmação na tela."
        ),
        executor=executor,
        descrever=lambda argumentos: f"Abrir o programa {argumentos.get('nome', '')}.",
        exige_confirmacao=pede_confirmacao,
    )
