"""Roteador online/offline: nuvem, queda de rede, 429, ambos fora e volta da rede.

Motores, sonda e relógio são falsos: nenhum teste usa rede.
"""

from collections.abc import AsyncIterator, Sequence
from typing import Any

import pytest
from openjarvis.core.types import Message, Role
from openjarvis.engine._base import EngineConnectionError
from openjarvis.engine._stubs import InferenceEngine

from alfred.engines.chatgpt_auth import RedeIndisponivel
from alfred.engines.router import (
    MENSAGEM_SEM_MOTOR,
    NOME_LOCAL,
    NOME_NUVEM,
    ErroSemMotor,
    RoteadorMotores,
)

MODELO_NUVEM = "gemini-2.5-flash"
MODELO_LOCAL = "qwen3-4b"
MENSAGENS = [Message(role=Role.USER, content="Oi")]


class RespostaHttp429(Exception):
    status_code = 429


class MotorFalso(InferenceEngine):
    engine_id = "falso"

    def __init__(self, nome: str, erro: Exception | None = None, texto: str = "ok") -> None:
        self.nome = nome
        self.erro = erro
        self.texto = texto
        self.modelos_usados: list[str] = []

    def generate(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> dict[str, Any]:
        self.modelos_usados.append(model)
        if self.erro is not None:
            raise self.erro
        return {"content": f"{self.texto} ({self.nome})", "usage": {}}

    async def stream(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        self.modelos_usados.append(model)
        if self.erro is not None:
            raise self.erro
        yield self.texto

    def list_models(self) -> list[str]:
        return [f"modelo-{self.nome}"]

    def health(self) -> bool:
        return self.erro is None


class Relogio:
    def __init__(self) -> None:
        self.agora = 0.0

    def __call__(self) -> float:
        return self.agora


class Sonda:
    """Devolve o próximo valor de uma lista e conta as chamadas."""

    def __init__(self, *valores: bool) -> None:
        self.valores = list(valores)
        self.chamadas = 0

    def __call__(self) -> bool:
        self.chamadas += 1
        return self.valores.pop(0) if len(self.valores) > 1 else self.valores[0]


def _roteador(
    nuvem: MotorFalso,
    local: MotorFalso,
    sonda: Sonda,
    relogio: Relogio,
) -> RoteadorMotores:
    return RoteadorMotores(
        nuvem,
        local,
        modelo_local=MODELO_LOCAL,
        sonda=sonda,
        relogio=relogio,
        validade_cache=30.0,
    )


def test_nuvem_ok_responde_pela_nuvem() -> None:
    nuvem, local = MotorFalso("nuvem"), MotorFalso("local")
    roteador = _roteador(nuvem, local, Sonda(True), Relogio())

    resposta = roteador.generate(MENSAGENS, model=MODELO_NUVEM)

    assert resposta["motor"] == NOME_NUVEM
    assert roteador.ultimo_motor == NOME_NUVEM
    assert local.modelos_usados == []


def test_queda_de_rede_refaz_no_foundry_com_o_modelo_local() -> None:
    nuvem = MotorFalso("nuvem", erro=EngineConnectionError("sem rede"))
    local = MotorFalso("local")
    roteador = _roteador(nuvem, local, Sonda(True), Relogio())

    resposta = roteador.generate(MENSAGENS, model=MODELO_NUVEM)

    assert resposta["motor"] == NOME_LOCAL
    assert local.modelos_usados == [MODELO_LOCAL]


def test_login_do_chatgpt_sem_rede_refaz_no_foundry() -> None:
    nuvem = MotorFalso("nuvem", erro=RedeIndisponivel("Não consegui falar com a OpenAI."))
    local = MotorFalso("local")
    roteador = _roteador(nuvem, local, Sonda(True), Relogio())

    assert roteador.generate(MENSAGENS, model=MODELO_NUVEM)["motor"] == NOME_LOCAL


def test_cota_429_refaz_no_foundry() -> None:
    nuvem = MotorFalso("nuvem", erro=RespostaHttp429("cota estourada"))
    local = MotorFalso("local")
    roteador = _roteador(nuvem, local, Sonda(True), Relogio())

    assert roteador.generate(MENSAGENS, model=MODELO_NUVEM)["motor"] == NOME_LOCAL


def test_erro_nao_recuperavel_nao_e_mascarado() -> None:
    nuvem = MotorFalso("nuvem", erro=ValueError("pedido inválido"))
    roteador = _roteador(nuvem, MotorFalso("local"), Sonda(True), Relogio())

    with pytest.raises(ValueError, match="pedido inválido"):
        roteador.generate(MENSAGENS, model=MODELO_NUVEM)


def test_nuvem_e_foundry_fora_geram_erro_em_portugues() -> None:
    nuvem = MotorFalso("nuvem", erro=EngineConnectionError("sem rede"))
    local = MotorFalso("local", erro=EngineConnectionError("serviço parado"))
    roteador = _roteador(nuvem, local, Sonda(True), Relogio())

    with pytest.raises(ErroSemMotor, match="Não há motor disponível") as erro:
        roteador.generate(MENSAGENS, model=MODELO_NUVEM)

    assert str(erro.value).startswith(MENSAGEM_SEM_MOTOR)
    assert "Motivo do Gemini: sem conexão com o Google" in str(erro.value)


def test_sem_foundry_a_sonda_fora_nao_impede_de_tentar_o_gemini() -> None:
    nuvem = MotorFalso("nuvem")
    roteador = RoteadorMotores(
        nuvem, None, modelo_local=MODELO_LOCAL, sonda=Sonda(False), relogio=Relogio()
    )

    resposta = roteador.generate(MENSAGENS, model=MODELO_NUVEM)

    assert resposta["motor"] == NOME_NUVEM


def test_limite_de_uso_aparece_como_motivo_na_mensagem() -> None:
    class Cota(Exception):
        code = 429

    nuvem = MotorFalso("nuvem", erro=Cota("cota"))
    roteador = RoteadorMotores(
        nuvem, None, modelo_local=MODELO_LOCAL, sonda=Sonda(True), relogio=Relogio()
    )

    with pytest.raises(ErroSemMotor, match="limite de uso do plano gratuito"):
        roteador.generate(MENSAGENS, model=MODELO_NUVEM)


def test_cliente_do_google_ausente_nao_vira_sem_conexao() -> None:
    erro = EngineConnectionError("Google client not available — set GEMINI_API_KEY")
    nuvem = MotorFalso("nuvem", erro=erro)
    roteador = RoteadorMotores(
        nuvem, None, modelo_local=MODELO_LOCAL, sonda=Sonda(True), relogio=Relogio()
    )

    with pytest.raises(ErroSemMotor) as capturado:
        roteador.generate(MENSAGENS, model=MODELO_NUVEM)

    assert "sem conexão" not in str(capturado.value)
    assert "ainda não foi iniciado com a chave" in str(capturado.value)


def test_trocar_a_nuvem_vale_na_proxima_resposta_e_limpa_o_ultimo_erro() -> None:
    quebrada = MotorFalso("velha", erro=EngineConnectionError("Google client not available"))
    roteador = RoteadorMotores(
        quebrada, None, modelo_local=MODELO_LOCAL, sonda=Sonda(True), relogio=Relogio()
    )
    with pytest.raises(ErroSemMotor):
        roteador.generate(MENSAGENS, model=MODELO_NUVEM)

    roteador.definir_nuvem(MotorFalso("nova"))

    assert roteador.generate(MENSAGENS, model=MODELO_NUVEM)["content"] == "ok (nova)"


def test_cloud_engine_real_so_ganha_cliente_do_google_ao_ser_recriado(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from alfred.engines.presets import criar_motor_nuvem

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    antes = criar_motor_nuvem()
    monkeypatch.setenv("GEMINI_API_KEY", "chave-falsa-so-para-teste")
    depois = criar_motor_nuvem()

    assert antes._google_client is None  # type: ignore[attr-defined]
    assert depois._google_client is not None  # type: ignore[attr-defined]


class RespostaHttp503(Exception):
    status_code = 503


def test_google_sobrecarregado_503_refaz_no_foundry() -> None:
    nuvem = MotorFalso("nuvem", erro=RespostaHttp503("alta demanda"))
    local = MotorFalso("local")
    roteador = _roteador(nuvem, local, Sonda(True), Relogio())

    resposta = roteador.generate(MENSAGENS, model=MODELO_NUVEM)

    assert resposta["motor"] == NOME_LOCAL


def test_google_sobrecarregado_sem_foundry_diz_o_motivo() -> None:
    nuvem = MotorFalso("nuvem", erro=RespostaHttp503("alta demanda"))
    roteador = RoteadorMotores(
        nuvem, None, modelo_local=MODELO_LOCAL, sonda=Sonda(True), relogio=Relogio()
    )

    with pytest.raises(ErroSemMotor, match="sobrecarregado \\(erro 503\\)"):
        roteador.generate(MENSAGENS, model=MODELO_NUVEM)


def test_tempo_esgotado_do_cliente_http_refaz_no_foundry() -> None:
    class ReadTimeout(Exception):
        pass

    nuvem = MotorFalso("nuvem", erro=ReadTimeout("sem resposta"))
    roteador = _roteador(nuvem, MotorFalso("local"), Sonda(True), Relogio())

    assert roteador.generate(MENSAGENS, model=MODELO_NUVEM)["motor"] == NOME_LOCAL


def test_sonda_fora_pula_a_nuvem_sem_esperar() -> None:
    nuvem, local = MotorFalso("nuvem"), MotorFalso("local")
    sonda = Sonda(False)
    roteador = _roteador(nuvem, local, sonda, Relogio())

    roteador.generate(MENSAGENS, model=MODELO_NUVEM)
    roteador.generate(MENSAGENS, model=MODELO_NUVEM)

    assert nuvem.modelos_usados == []
    assert local.modelos_usados == [MODELO_LOCAL, MODELO_LOCAL]
    assert sonda.chamadas == 1, "o resultado da sonda deve ficar em cache"


def test_volta_da_rede_restaura_a_nuvem_depois_da_validade() -> None:
    nuvem, local = MotorFalso("nuvem"), MotorFalso("local")
    relogio = Relogio()
    roteador = _roteador(nuvem, local, Sonda(False, True), relogio)

    assert roteador.generate(MENSAGENS, model=MODELO_NUVEM)["motor"] == NOME_LOCAL

    relogio.agora = 31.0
    assert roteador.generate(MENSAGENS, model=MODELO_NUVEM)["motor"] == NOME_NUVEM


def test_queda_marcada_pela_falha_evita_nova_tentativa_na_nuvem() -> None:
    nuvem = MotorFalso("nuvem", erro=EngineConnectionError("sem rede"))
    local = MotorFalso("local")
    sonda = Sonda(True)
    roteador = _roteador(nuvem, local, sonda, Relogio())

    roteador.generate(MENSAGENS, model=MODELO_NUVEM)
    roteador.generate(MENSAGENS, model=MODELO_NUVEM)

    assert len(nuvem.modelos_usados) == 1


@pytest.mark.asyncio
async def test_stream_refaz_no_foundry_quando_a_nuvem_falha_antes_do_primeiro_pedaco() -> None:
    nuvem = MotorFalso("nuvem", erro=EngineConnectionError("sem rede"))
    local = MotorFalso("local", texto="pedaço local")
    roteador = _roteador(nuvem, local, Sonda(True), Relogio())

    pedacos = [p async for p in roteador.stream(MENSAGENS, model=MODELO_NUVEM)]

    assert pedacos == ["pedaço local"]
    assert roteador.ultimo_motor == NOME_LOCAL


def test_list_models_inclui_nuvem_sem_rede() -> None:
    roteador = _roteador(MotorFalso("nuvem"), MotorFalso("local"), Sonda(False), Relogio())
    assert roteador.list_models() == ["modelo-nuvem", "modelo-local"]


def test_sem_motor_local_e_nuvem_fora_gera_erro_claro() -> None:
    nuvem = MotorFalso("nuvem", erro=EngineConnectionError("sem rede"))
    roteador = RoteadorMotores(
        nuvem, None, modelo_local=MODELO_LOCAL, sonda=Sonda(True), relogio=Relogio()
    )

    with pytest.raises(ErroSemMotor, match="Não há motor disponível"):
        roteador.generate(MENSAGENS, model=MODELO_NUVEM)


def test_estado_informa_motor_que_respondeu_e_se_a_nuvem_esta_no_ar() -> None:
    nuvem, local = MotorFalso("nuvem"), MotorFalso("local")
    roteador = _roteador(nuvem, local, Sonda(True), Relogio())
    assert roteador.estado() == {
        "motor": None,
        "modelo_local": MODELO_LOCAL,
        "nuvem_online": False,
        "preferido": NOME_NUVEM,
    }

    roteador.generate(MENSAGENS, model=MODELO_NUVEM)

    assert roteador.estado() == {
        "motor": NOME_NUVEM,
        "modelo_local": MODELO_LOCAL,
        "nuvem_online": True,
        "preferido": NOME_NUVEM,
    }


def test_trocar_o_motor_principal_vale_na_proxima_resposta_sem_reiniciar() -> None:
    nuvem, local = MotorFalso("nuvem"), MotorFalso("local")
    roteador = _roteador(nuvem, local, Sonda(True), Relogio())
    assert roteador.generate(MENSAGENS, model=MODELO_NUVEM)["motor"] == NOME_NUVEM

    roteador.definir_preferir_local(True)

    assert roteador.estado()["preferido"] == NOME_LOCAL
    assert roteador.estado()["motor"] is None
    assert roteador.generate(MENSAGENS, model=MODELO_NUVEM)["motor"] == NOME_LOCAL

    roteador.definir_preferir_local(False)

    assert roteador.generate(MENSAGENS, model=MODELO_NUVEM)["motor"] == NOME_NUVEM


def test_sem_motor_local_lista_modelos_e_saude_seguem_a_nuvem() -> None:
    roteador = RoteadorMotores(
        MotorFalso("nuvem"), None, modelo_local=MODELO_LOCAL, sonda=Sonda(False), relogio=Relogio()
    )

    assert roteador.list_models() == ["modelo-nuvem"]
    assert roteador.health() is False


def _roteador_local_primeiro(
    nuvem: MotorFalso, local: MotorFalso | None, sonda: Sonda
) -> RoteadorMotores:
    return RoteadorMotores(
        nuvem,
        local,
        modelo_local=MODELO_LOCAL,
        sonda=sonda,
        relogio=Relogio(),
        validade_cache=30.0,
        preferir_local=True,
    )


def test_foundry_primeiro_responde_pelo_foundry_sem_tocar_na_nuvem() -> None:
    nuvem, local = MotorFalso("nuvem"), MotorFalso("local")
    roteador = _roteador_local_primeiro(nuvem, local, Sonda(True))

    resposta = roteador.generate(MENSAGENS, model=MODELO_NUVEM)

    assert resposta["motor"] == NOME_LOCAL
    assert local.modelos_usados == [MODELO_LOCAL]
    assert nuvem.modelos_usados == []


def test_foundry_primeiro_cai_para_a_nuvem_quando_o_foundry_falha() -> None:
    nuvem = MotorFalso("nuvem")
    local = MotorFalso("local", erro=EngineConnectionError("foundry fora"))
    roteador = _roteador_local_primeiro(nuvem, local, Sonda(True))

    resposta = roteador.generate(MENSAGENS, model=MODELO_NUVEM)

    assert resposta["motor"] == NOME_NUVEM
    assert nuvem.modelos_usados == [MODELO_NUVEM]


def test_foundry_primeiro_sem_foundry_instalado_usa_a_nuvem() -> None:
    nuvem = MotorFalso("nuvem")
    roteador = _roteador_local_primeiro(nuvem, None, Sonda(True))

    resposta = roteador.generate(MENSAGENS, model=MODELO_NUVEM)

    assert resposta["motor"] == NOME_NUVEM


def test_foundry_primeiro_com_os_dois_fora_gera_erro_claro() -> None:
    nuvem = MotorFalso("nuvem")
    local = MotorFalso("local", erro=EngineConnectionError("foundry fora"))
    roteador = _roteador_local_primeiro(nuvem, local, Sonda(False))

    with pytest.raises(ErroSemMotor, match="Não há motor disponível"):
        roteador.generate(MENSAGENS, model=MODELO_NUVEM)
    assert nuvem.modelos_usados == []


@pytest.mark.asyncio
async def test_foundry_primeiro_stream_usa_o_foundry() -> None:
    nuvem, local = MotorFalso("nuvem"), MotorFalso("local", texto="oi")
    roteador = _roteador_local_primeiro(nuvem, local, Sonda(True))

    pedacos = [p async for p in roteador.stream(MENSAGENS, model=MODELO_NUVEM)]

    assert pedacos == ["oi"]
    assert roteador.ultimo_motor == NOME_LOCAL
    assert nuvem.modelos_usados == []


def test_conteudo_de_terceiros_com_foundry_principal_nao_vai_a_nuvem() -> None:
    nuvem = MotorFalso("nuvem")
    local = MotorFalso("local", erro=EngineConnectionError("foundry fora"))
    roteador = _roteador_local_primeiro(nuvem, local, Sonda(True))

    with pytest.raises(ErroSemMotor):
        roteador.gerar_sem_nuvem_de_reserva(MENSAGENS, model=MODELO_NUVEM)
    assert nuvem.modelos_usados == []


def test_conteudo_de_terceiros_com_nuvem_principal_segue_a_escolha() -> None:
    nuvem = MotorFalso("nuvem")
    local = MotorFalso("local")
    roteador = _roteador_local_primeiro(nuvem, local, Sonda(True))
    roteador._preferir_local = False  # a nuvem é a principal, escolha do usuário

    resposta = roteador.gerar_sem_nuvem_de_reserva(MENSAGENS, model=MODELO_NUVEM)

    assert resposta["motor"] == NOME_NUVEM


class _NuvemSemChave(MotorFalso):
    def list_models(self) -> list[str]:
        return []


def test_list_models_anuncia_o_modelo_configurado_quando_a_nuvem_nao_lista() -> None:
    roteador = RoteadorMotores(
        _NuvemSemChave("nuvem"),
        MotorFalso("local"),
        modelo_local="modelo-local",
        modelo_nuvem="gemini-2.5-flash",
    )
    assert roteador.list_models() == ["gemini-2.5-flash", "modelo-local"]


def test_list_models_nao_duplica_e_tolera_erro_da_nuvem() -> None:
    class Quebrada(MotorFalso):
        def list_models(self) -> list[str]:
            raise EngineConnectionError("sem rede")

    roteador = RoteadorMotores(
        Quebrada("nuvem"), None, modelo_local="m", modelo_nuvem="gemini-2.5-flash"
    )
    assert roteador.list_models() == ["gemini-2.5-flash"]
    duplicado = RoteadorMotores(
        MotorFalso("nuvem"), None, modelo_local="m", modelo_nuvem="modelo-nuvem"
    )
    assert duplicado.list_models() == ["modelo-nuvem"]


class Http503(Exception):
    status_code = 503


class Http404(Exception):
    status_code = 404


class NuvemPorModelo(InferenceEngine):
    """Cada modelo responde (texto) ou falha (exceção), como as filas separadas do Google."""

    engine_id = "por-modelo"

    def __init__(self, resultados: dict[str, Exception | str]) -> None:
        self.resultados = resultados
        self.pedidos: list[str] = []

    def generate(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> dict[str, Any]:
        self.pedidos.append(model)
        resultado = self.resultados[model]
        if isinstance(resultado, Exception):
            raise resultado
        return {"content": resultado, "usage": {}}

    async def stream(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        raise NotImplementedError
        yield ""

    def list_models(self) -> list[str]:
        return list(self.resultados)

    def health(self) -> bool:
        return True


def _roteador_com_reserva(nuvem: InferenceEngine, **extra: Any) -> RoteadorMotores:
    return RoteadorMotores(
        nuvem,
        extra.pop("local", None),
        modelo_local=MODELO_LOCAL,
        sonda=Sonda(True),
        relogio=Relogio(),
        modelos_reserva=("a", "b", "c", "d"),
        **extra,
    )


def test_modelo_sobrecarregado_tenta_o_proximo_modelo() -> None:
    nuvem = NuvemPorModelo({"a": Http503("alta demanda"), "b": "resposta de b"})
    roteador = _roteador_com_reserva(nuvem)

    resposta = roteador.generate(MENSAGENS, model="a")

    assert resposta["content"] == "resposta de b"
    assert resposta["motor"] == NOME_NUVEM
    assert nuvem.pedidos == ["a", "b"]


def test_modelo_ausente_ou_sem_cota_tambem_tenta_o_proximo() -> None:
    nuvem = NuvemPorModelo({"a": Http404("nao existe"), "b": RespostaHttp429("cota"), "c": "ok c"})
    roteador = _roteador_com_reserva(nuvem)

    assert roteador.generate(MENSAGENS, model="a")["content"] == "ok c"
    assert nuvem.pedidos == ["a", "b", "c"]


def test_para_depois_de_tres_modelos_e_vai_ao_foundry() -> None:
    nuvem = NuvemPorModelo({m: Http503("alta demanda") for m in "abcd"})
    local = MotorFalso("local")
    roteador = _roteador_com_reserva(nuvem, local=local)

    resposta = roteador.generate(MENSAGENS, model="a")

    assert nuvem.pedidos == ["a", "b", "c"]
    assert resposta["motor"] == NOME_LOCAL


def test_sem_foundry_a_falha_do_ultimo_modelo_vira_erro_para_a_tela() -> None:
    nuvem = NuvemPorModelo({m: Http503("alta demanda") for m in "abcd"})
    roteador = _roteador_com_reserva(nuvem)

    with pytest.raises(ErroSemMotor, match="sobrecarregado"):
        roteador.generate(MENSAGENS, model="a")


def test_erro_que_nao_e_do_modelo_nao_troca_de_modelo() -> None:
    nuvem = NuvemPorModelo({"a": ValueError("pedido inválido"), "b": "ok"})
    roteador = _roteador_com_reserva(nuvem)

    with pytest.raises(ValueError):
        roteador.generate(MENSAGENS, model="a")
    assert nuvem.pedidos == ["a"]


def test_sem_modelos_de_reserva_o_comportamento_antigo_segue() -> None:
    nuvem = NuvemPorModelo({"a": Http503("alta demanda")})
    roteador = RoteadorMotores(
        nuvem, None, modelo_local=MODELO_LOCAL, sonda=Sonda(True), relogio=Relogio()
    )

    with pytest.raises(ErroSemMotor):
        roteador.generate(MENSAGENS, model="a")
    assert nuvem.pedidos == ["a"]


def test_foundry_aberto_depois_do_alfred_passa_a_ser_usado() -> None:
    nuvem = MotorFalso("nuvem", erro=EngineConnectionError("sem rede"))
    local = MotorFalso("local")
    abertos: list[int] = []
    relogio = Relogio()

    def fabrica() -> InferenceEngine | None:
        abertos.append(1)
        return local if len(abertos) >= 2 else None

    roteador = RoteadorMotores(
        nuvem,
        None,
        modelo_local=MODELO_LOCAL,
        sonda=Sonda(True),
        relogio=relogio,
        fabrica_local=fabrica,
    )

    with pytest.raises(ErroSemMotor):
        roteador.generate(MENSAGENS, model=MODELO_NUVEM)
    # Dentro do intervalo, o Foundry não é procurado de novo.
    with pytest.raises(ErroSemMotor):
        roteador.generate(MENSAGENS, model=MODELO_NUVEM)
    assert len(abertos) == 1

    relogio.agora = 120.0
    resposta = roteador.generate(MENSAGENS, model=MODELO_NUVEM)

    assert resposta["motor"] == NOME_LOCAL
    assert len(abertos) == 2
