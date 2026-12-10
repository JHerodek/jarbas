import ast
import time
from pathlib import Path

import pytest

from jarbas.tools.basic import build_basic_tools
from jarbas.tools.files import build_file_tools
from jarbas.tools.registry import ToolRegistry
from jarbas.widgets.terminal import PowerShellSession, TerminalError, TerminalWidget

SRC = Path(__file__).resolve().parents[2] / "src" / "jarbas"


class FakeSession:
    def __init__(self, output: list[str]) -> None:
        self.written: list[str] = []
        self.closed = False
        self._output = output

    def write(self, text: str) -> None:
        self.written.append(text)

    def read_lines(self) -> list[str]:
        return list(self._output)

    def close(self) -> None:
        self.closed = True


def _imports_of(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
        elif isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
    return found


def test_entrada_do_usuario_chega_ao_shell_e_saida_volta_ao_widget(tmp_path: Path) -> None:
    sessao = FakeSession(["Microsoft Windows", "PS C:\\> "])
    widget = TerminalWidget([tmp_path], start_session=lambda cwd: sessao)

    widget.open()
    widget.send("dir")
    widget.close()

    assert sessao.written == ["dir"]
    assert widget.lines == ["Microsoft Windows", "PS C:\\> "]


def test_fechar_encerra_o_processo_do_shell(tmp_path: Path) -> None:
    sessao = FakeSession([])
    widget = TerminalWidget([tmp_path], start_session=lambda cwd: sessao)
    widget.open()

    widget.close()

    assert sessao.closed


def test_envio_com_terminal_fechado_e_recusado(tmp_path: Path) -> None:
    widget = TerminalWidget([tmp_path], start_session=lambda cwd: FakeSession([]))

    with pytest.raises(TerminalError, match="Terminal fechado"):
        widget.send("dir")


def test_comeca_na_primeira_pasta_permitida(tmp_path: Path) -> None:
    pastas: list[Path] = []

    def inicia(cwd: Path) -> FakeSession:
        pastas.append(cwd)
        return FakeSession([])

    widget = TerminalWidget([tmp_path], start_session=inicia)
    widget.open()
    widget.close()

    assert pastas == [tmp_path.resolve()]


def test_nenhuma_ferramenta_do_registro_tem_acesso_ao_terminal(tmp_path: Path) -> None:
    registro = build_file_tools(build_basic_tools(ToolRegistry(), apps={}), [tmp_path])

    nomes = {spec.name for spec in registro.specs()}

    assert not any(termo in nome for nome in nomes for termo in ("term", "shell", "send"))


def test_modulos_de_motor_voz_e_ferramentas_nao_importam_o_terminal() -> None:
    proibido = "jarbas.widgets.terminal"
    for pasta in ("tools", "engines", "voice"):
        for arquivo in (SRC / pasta).rglob("*.py"):
            assert proibido not in _imports_of(arquivo), arquivo


def test_saida_do_terminal_nao_chega_ao_motor() -> None:
    modulo = (SRC / "widgets" / "terminal.py").read_text(encoding="utf-8")

    assert "jarbas.engines" not in modulo
    assert "jarbas.voice" not in modulo


def _espera_saida(widget: TerminalWidget, trecho: str, limite: float = 10.0) -> None:
    """Espera a saída do PowerShell chegar antes de fechar, senão o texto pode se perder."""
    fim = time.monotonic() + limite
    while time.monotonic() < fim:
        if any(trecho in linha for linha in widget.lines):
            return
        time.sleep(0.1)


@pytest.mark.windows
def test_powershell_real_recebe_e_devolve_texto(tmp_path: Path) -> None:
    widget = TerminalWidget([tmp_path])
    widget.open()
    widget.send("Write-Output 'ola-jarbas'")
    _espera_saida(widget, "ola-jarbas")
    widget.send("exit")
    widget.close()

    assert any("ola-jarbas" in linha for linha in widget.lines)


@pytest.mark.windows
def test_fechar_termina_o_powershell_real(tmp_path: Path) -> None:
    sessao = PowerShellSession(tmp_path)
    widget = TerminalWidget([tmp_path], start_session=lambda cwd: sessao)
    widget.open()

    widget.close()

    assert not sessao.running


@pytest.mark.windows
def test_saida_com_acentos_chega_intacta(tmp_path: Path) -> None:
    """Texto acentuado do PowerShell precisa voltar sem caracteres quebrados (F5-T13)."""
    widget = TerminalWidget([tmp_path])
    widget.open()
    widget.send('Write-Output "ação"')
    _espera_saida(widget, "ação")
    widget.send("exit")
    widget.close()

    assert any("ação" in linha for linha in widget.lines)


class DeadSession(FakeSession):
    """O shell saiu (ex.: `exit`): escrever no pipe falha."""

    def write(self, text: str) -> None:
        raise TerminalError("Terminal fechado.")


def test_shell_que_saiu_vira_erro_e_libera_o_terminal(tmp_path: Path) -> None:
    sessions: list[FakeSession] = []

    def start(cwd: Path) -> FakeSession:
        session = DeadSession([]) if not sessions else FakeSession([])
        sessions.append(session)
        return session

    terminal = TerminalWidget([tmp_path], start_session=start)
    terminal.open()
    with pytest.raises(TerminalError):
        terminal.send("dir")
    assert sessions[0].closed

    terminal.open()  # reabrir começa um shell novo
    terminal.send("dir")
    assert sessions[1].written == ["dir"]


def test_powershell_session_converte_pipe_quebrado_em_terminal_error() -> None:
    class Pipe:
        def write(self, text: str) -> None:
            raise BrokenPipeError

        def flush(self) -> None:
            pass

    class Process:
        stdin = Pipe()

        def poll(self) -> None:
            return None

    session = PowerShellSession.__new__(PowerShellSession)
    session._process = Process()  # type: ignore[assignment]
    with pytest.raises(TerminalError, match="Terminal fechado"):
        session.write("dir")
