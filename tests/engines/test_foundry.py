"""Motor Foundry Local: descoberta de endereço, recusa de host remoto e modelos.

Sem rede real: o comando e o servidor são simulados.
"""

import subprocess
from typing import Any

import httpx
import pytest
import respx
from openjarvis.core.registry import EngineRegistry

from alfred.engines.foundry import (
    COMANDO_INICIAR,
    COMANDO_STATUS,
    MODELO_PADRAO,
    ErroFoundry,
    FoundryEngine,
    descobrir_endereco,
    endereco_da_saida,
    validar_localhost,
)
from alfred.extensions import registrar_extensoes


class ExecutorFalso:
    """Imita `subprocess.run` e guarda os argumentos recebidos."""

    def __init__(self, saida: str = "", erro: Exception | None = None) -> None:
        self.saida = saida
        self.erro = erro
        self.argumentos: list[Any] = []

    def __call__(self, args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.argumentos.append(args)
        if self.erro is not None:
            raise self.erro
        return subprocess.CompletedProcess(args, 0, stdout=self.saida, stderr="")


def test_extrai_endereco_local_da_saida_do_status() -> None:
    saida = "Foundry Local service is running on http://127.0.0.1:53392/"
    assert endereco_da_saida(saida) == "http://127.0.0.1:53392"


def test_recusa_endereco_remoto_na_saida() -> None:
    with pytest.raises(ErroFoundry, match="só aceita endereços locais"):
        endereco_da_saida("servico em http://10.0.0.5:9000")


def test_saida_sem_endereco_gera_erro_claro() -> None:
    with pytest.raises(ErroFoundry, match="não informou o endereço"):
        endereco_da_saida("nenhum endereço aqui")


@pytest.mark.parametrize("url", ["http://localhost:5000", "http://127.0.0.1:1234"])
def test_aceita_localhost_e_127(url: str) -> None:
    assert validar_localhost(url) == url


@pytest.mark.parametrize(
    "url", ["http://example.com:80", "http://192.168.0.2:8000", "ftp://127.0.0.1"]
)
def test_recusa_host_nao_local_e_esquema_estranho(url: str) -> None:
    with pytest.raises(ErroFoundry):
        validar_localhost(url)


def test_descoberta_usa_argumentos_fixos() -> None:
    executor = ExecutorFalso(saida="http://127.0.0.1:53392")

    assert descobrir_endereco(executor) == "http://127.0.0.1:53392"
    assert executor.argumentos == [list(COMANDO_STATUS)]


class ExecutorQueSobe:
    """Status sem endereço até o `start`; depois informa o endereço."""

    def __init__(self) -> None:
        self.argumentos: list[Any] = []
        self.no_ar = False

    def __call__(self, args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.argumentos.append(args)
        if args == list(COMANDO_INICIAR):
            self.no_ar = True
            return subprocess.CompletedProcess(args, 0, stdout="Starting...", stderr="")
        saida = (
            "http://127.0.0.1:5555" if self.no_ar else "Model management service is not running!"
        )
        return subprocess.CompletedProcess(args, 0, stdout=saida, stderr="")


def test_servico_parado_e_iniciado_com_argumentos_fixos() -> None:
    executor = ExecutorQueSobe()

    assert descobrir_endereco(executor) == "http://127.0.0.1:5555"
    assert executor.argumentos == [
        list(COMANDO_STATUS),
        list(COMANDO_INICIAR),
        list(COMANDO_STATUS),
    ]


def test_servico_que_nao_sobe_gera_erro_claro() -> None:
    executor = ExecutorFalso(saida="not running")

    with pytest.raises(ErroFoundry, match="não informou o endereço"):
        descobrir_endereco(executor, lambda _s: None)
    assert executor.argumentos[1] == list(COMANDO_INICIAR)


def test_mensagem_de_erro_traz_o_que_o_foundry_respondeu() -> None:
    executor = ExecutorFalso(saida="Service is not running. Reason: licença pendente")

    with pytest.raises(ErroFoundry, match="licença pendente"):
        descobrir_endereco(executor, lambda _s: None)


def test_mensagem_de_erro_nao_vaza_segredo() -> None:
    executor = ExecutorFalso(saida="falhou com key=AIzaSyFAKEFAKEFAKE1234")

    with pytest.raises(ErroFoundry) as erro:
        descobrir_endereco(executor, lambda _s: None)
    assert "AIzaSyFAKE" not in str(erro.value)


class ExecutorLento:
    """O `start` volta logo, mas o status só informa o endereço na terceira consulta depois dele."""

    def __init__(self) -> None:
        self.argumentos: list[Any] = []
        self.consultas_apos_iniciar = 0
        self.iniciado = False

    def __call__(self, args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.argumentos.append(args)
        if args == list(COMANDO_INICIAR):
            self.iniciado = True
            return subprocess.CompletedProcess(args, 0, stdout="", stderr="")
        if self.iniciado:
            self.consultas_apos_iniciar += 1
        no_ar = self.consultas_apos_iniciar >= 3
        saida = "http://localhost:6001/openai/status" if no_ar else "starting"
        return subprocess.CompletedProcess(args, 0, stdout=saida, stderr="")


def test_espera_o_servico_responder_depois_de_iniciar() -> None:
    esperas: list[float] = []
    executor = ExecutorLento()

    assert descobrir_endereco(executor, esperas.append) == "http://localhost:6001"
    assert len(esperas) == 2


def test_endereco_na_saida_do_start_basta() -> None:
    def executar(args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        saida = "ok http://127.0.0.1:7000" if args == list(COMANDO_INICIAR) else "parado"
        return subprocess.CompletedProcess(args, 0, stdout=saida, stderr="")

    assert descobrir_endereco(executar, lambda _s: None) == "http://127.0.0.1:7000"


def test_saida_com_nuls_de_utf16_ainda_acha_o_endereco() -> None:
    texto = "http://127.0.0.1:5000".replace("", "\x00")
    executor = ExecutorFalso(saida=texto)

    assert descobrir_endereco(executor) == "http://127.0.0.1:5000"


def test_comando_ausente_gera_mensagem_em_portugues() -> None:
    executor = ExecutorFalso(erro=FileNotFoundError("foundry"))

    with pytest.raises(ErroFoundry, match="não está instalado"):
        descobrir_endereco(executor)


def test_timeout_gera_mensagem_em_portugues() -> None:
    executor = ExecutorFalso(erro=subprocess.TimeoutExpired(cmd="foundry", timeout=10))

    with pytest.raises(ErroFoundry, match="não respondeu"):
        descobrir_endereco(executor)


def test_motor_sem_host_descobre_o_endereco(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FOUNDRY_HOST", raising=False)
    executor = ExecutorFalso(saida="http://localhost:7777")

    motor = FoundryEngine(executar=executor)

    assert motor._host == "http://localhost:7777"


def test_motor_recusa_host_remoto_explicito() -> None:
    with pytest.raises(ErroFoundry):
        FoundryEngine(host="http://10.0.0.5:9000", executar=ExecutorFalso())


@respx.mock
def test_lista_modelos_no_endereco_local() -> None:
    respx.get("http://127.0.0.1:5555/v1/models").mock(
        return_value=httpx.Response(200, json={"data": [{"id": MODELO_PADRAO}]})
    )
    motor = FoundryEngine(host="http://127.0.0.1:5555", executar=ExecutorFalso())

    assert motor.list_models() == [MODELO_PADRAO]


def test_modelo_padrao_e_qwen3_4b() -> None:
    assert MODELO_PADRAO == "qwen3-4b"


def test_registrar_extensoes_registra_o_motor_foundry() -> None:
    assert registrar_extensoes() == ("foundry", "outlook_web", "teams_web")
    assert EngineRegistry.get("foundry") is FoundryEngine


def test_ambiente_do_foundry_poe_a_pasta_dos_atalhos_no_path() -> None:
    from alfred.engines.foundry import ambiente_do_foundry

    local = "C:\\Users\\u\\AppData\\Local"
    base = {"Path": "C:\\Ferramentas", "LOCALAPPDATA": local, "X_TOKEN": "s"}

    ambiente = ambiente_do_foundry(base, "win32")

    assert ambiente["Path"].endswith(local + "\\Microsoft\\WindowsApps")
    assert "PATH" not in ambiente
    assert "X_TOKEN" not in ambiente
    assert ambiente_do_foundry(ambiente, "win32")["Path"].count("WindowsApps") == 1


def test_ambiente_do_foundry_fora_do_windows_nao_mexe_no_path() -> None:
    from alfred.engines.foundry import ambiente_do_foundry

    base = {"PATH": "/usr/bin", "LOCALAPPDATA": "/x"}

    assert ambiente_do_foundry(base, "linux") == base


def test_cli_novo_sem_service_cai_para_server_com_argumentos_fixos() -> None:
    from alfred.engines.foundry import COMANDOS_SERVIDOR_NOVO

    chamadas: list[Any] = []

    def executor(args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        chamadas.append(args)
        if args[:2] == ["foundry", "service"]:
            return subprocess.CompletedProcess(
                args, 1, stdout="", stderr="Unrecognized command or argument 'service'."
            )
        return subprocess.CompletedProcess(args, 0, stdout="http://127.0.0.1:6000", stderr="")

    assert descobrir_endereco(executor) == "http://127.0.0.1:6000"
    assert chamadas == [list(COMANDO_STATUS), list(COMANDOS_SERVIDOR_NOVO[0])]
