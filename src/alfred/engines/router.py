"""Roteador online/offline: tenta a nuvem e, se ela falhar, refaz o pedido no Foundry Local.

Falhas recuperáveis: rede fora, tempo esgotado e cota estourada (HTTP 429).
Quando o Foundry troca o pedido, troca também o nome do modelo. A conectividade
da nuvem é verificada com cache curto, para não esperar o tempo limite a cada pedido.
"""

from __future__ import annotations

import asyncio
import logging
import socket
import time
from collections.abc import AsyncIterator, Callable, Sequence
from typing import Any

from openjarvis.core.types import Message
from openjarvis.engine._base import EngineConnectionError
from openjarvis.engine._stubs import InferenceEngine

from alfred.segredos import ocultar_segredos

_log = logging.getLogger(__name__)

NOME_NUVEM = "nuvem"
NOME_LOCAL = "foundry"
VALIDADE_CACHE_SEGUNDOS = 30.0
HOST_SONDA = "generativelanguage.googleapis.com"
PORTA_SONDA = 443
TIMEOUT_SONDA_SEGUNDOS = 2.0
# Quando o modelo da nuvem está sobrecarregado (503), some ou estoura a cota, o pedido tenta
# outros modelos antes de desistir (cada modelo tem a sua própria fila e a sua própria cota).
MAX_TENTATIVAS_NUVEM = 3
# O Foundry só é procurado de novo depois desse intervalo, para o chat não esperar a cada pedido.
ESPERA_NOVA_BUSCA_LOCAL_SEGUNDOS = 60.0

MENSAGEM_SEM_MOTOR = (
    "Não há motor disponível agora: o Gemini não respondeu (confira a chave em Configurações "
    "e a conexão) e o Foundry Local também não. Corrija um dos dois e tente de novo."
)


class ErroSemMotor(Exception):
    """Nem a nuvem nem o Foundry Local responderam. Mensagem para o usuário."""


def sonda_padrao(host: str = HOST_SONDA) -> bool:
    """Testa se a nuvem é alcançável, com conexão TCP curta. Não envia dados."""
    try:
        with socket.create_connection((host, PORTA_SONDA), timeout=TIMEOUT_SONDA_SEGUNDOS):
            return True
    except OSError:
        return False


def codigo_http(exc: BaseException) -> int | None:
    for atributo in ("status_code", "code"):
        valor = getattr(exc, atributo, None)
        if isinstance(valor, int):
            return valor
    resposta = getattr(exc, "response", None)
    valor = getattr(resposta, "status_code", None)
    return valor if isinstance(valor, int) else None


def descrever_falha_de_rede(exc: BaseException) -> str:
    """Motivo curto, em pt-BR e sem dados sensíveis, de uma falha recuperável da nuvem."""
    if codigo_http(exc) == 429:
        return "o limite de uso do plano gratuito foi atingido"
    if isinstance(exc, TimeoutError) or "timeout" in type(exc).__name__.lower():
        return "o Google demorou demais para responder"
    codigo = codigo_http(exc)
    if codigo is not None and codigo >= 500:
        return f"o Google está sobrecarregado (erro {codigo})"
    if isinstance(exc, EngineConnectionError) and "not available" in str(exc):
        # O OpenJarvis só cria o cliente do Google se a chave existir ao iniciar.
        return (
            "o Gemini ainda não foi iniciado com a chave (salve-a em Configurações e tente de novo)"
        )
    if isinstance(exc, (EngineConnectionError, ConnectionError, OSError)):
        return "sem conexão com o Google (confira internet, VPN ou proxy)"
    return f"erro {type(exc).__name__}"


def e_falha_recuperavel(exc: BaseException) -> bool:
    """Rede fora, tempo esgotado ou cota (429): o pedido vai para o Foundry Local."""
    if isinstance(exc, (EngineConnectionError, TimeoutError, ConnectionError, OSError)):
        return True
    if "timeout" in type(exc).__name__.lower():
        return True
    codigo = codigo_http(exc)
    return codigo == 429 or (codigo is not None and 500 <= codigo <= 599)


def deve_tentar_outro_modelo(exc: BaseException) -> bool:
    """Falha do modelo e não da conexão: sobrecarga (5xx), modelo ausente (404) ou cota (429)."""
    codigo = codigo_http(exc)
    return codigo is not None and (codigo in (404, 429) or 500 <= codigo <= 599)


# O OpenJarvis não tem tipos para InferenceEngine; o mypy a vê como Any.
class RoteadorMotores(InferenceEngine):  # type: ignore[misc]
    """Motor que escolhe nuvem ou Foundry Local conforme a conectividade e as falhas."""

    engine_id = "roteador"

    def __init__(
        self,
        nuvem: InferenceEngine,
        local: InferenceEngine | None,
        *,
        modelo_local: str,
        sonda: Callable[[], bool] = sonda_padrao,
        relogio: Callable[[], float] = time.monotonic,
        validade_cache: float = VALIDADE_CACHE_SEGUNDOS,
        preferir_local: bool = False,
        modelo_nuvem: str | None = None,
        ao_falhar_nuvem: Callable[[], None] | None = None,
        modelos_reserva: Sequence[str] = (),
        fabrica_local: Callable[[], InferenceEngine | None] | None = None,
    ) -> None:
        self._nuvem = nuvem
        self._modelos_reserva = tuple(modelos_reserva)
        self._fabrica_local = fabrica_local
        self._local_tentado_em: float | None = None
        self._modelo_nuvem = modelo_nuvem
        # Nomes trocados (ex.: aposentado -> atual): telas abertas ainda pedem o nome antigo.
        self._substituicoes: dict[str, str] = {}
        self._ao_falhar_nuvem = ao_falhar_nuvem
        # Motor principal escolhido na tela: Foundry primeiro (com nuvem de reserva) ou
        # nuvem primeiro (com Foundry de reserva, comportamento padrão deste roteador).
        self._preferir_local = preferir_local
        self._local = local
        self._modelo_local = modelo_local
        self._sonda = sonda
        self._relogio = relogio
        self._validade = validade_cache
        self._nuvem_online: bool | None = None
        self._verificado_em = 0.0
        self.ultimo_motor: str | None = None
        self._ultimo_erro_nuvem: BaseException | None = None

    def _erro_sem_motor(self) -> ErroSemMotor:
        """Erro para a tela, com o motivo da última falha da nuvem quando houve uma."""
        if self._ultimo_erro_nuvem is None:
            return ErroSemMotor(MENSAGEM_SEM_MOTOR)
        motivo = descrever_falha_de_rede(self._ultimo_erro_nuvem)
        return ErroSemMotor(f"{MENSAGEM_SEM_MOTOR} Motivo do Gemini: {motivo}.")

    def _traduzir(self, modelo: str) -> str:
        return self._substituicoes.get(modelo, modelo)

    def _nuvem_falhou(self, erro: BaseException | None = None) -> None:
        """Avisa quem escolhe o modelo (a escolha automática) de que a nuvem falhou."""
        self._ultimo_erro_nuvem = erro
        if erro is not None:
            _log.warning("A nuvem falhou: %s: %s", type(erro).__name__, ocultar_segredos(str(erro)))
        if self._ao_falhar_nuvem is not None:
            try:
                self._ao_falhar_nuvem()
            except Exception:  # o aviso nunca atrapalha a resposta ao usuário
                pass

    def _obter_local(self) -> InferenceEngine | None:
        """O Foundry, se está no ar; senão, procura de novo (a cada 60 s, no máximo).

        O Foundry pode ser aberto depois do Alfred; sem isso ele ficaria desligado até reiniciar.
        """
        if self._local is None and self._fabrica_local is not None:
            agora = self._relogio()
            if (
                self._local_tentado_em is None
                or agora - self._local_tentado_em >= ESPERA_NOVA_BUSCA_LOCAL_SEGUNDOS
            ):
                self._local_tentado_em = agora
                try:
                    self._local = self._fabrica_local()
                except Exception as exc:  # a busca nunca atrapalha o pedido
                    _log.info("O Foundry Local segue indisponível: %s", ocultar_segredos(str(exc)))
        return self._local

    def _nuvem_disponivel(self) -> bool:
        agora = self._relogio()
        if self._nuvem_online is None or agora - self._verificado_em >= self._validade:
            self._nuvem_online = self._sonda()
            self._verificado_em = agora
        return self._nuvem_online

    def _tentar_nuvem(self) -> bool:
        """A sonda é só um atalho para ir ao Foundry sem esperar. Ela erra (DNS lento, VPN,
        proxy). Sem Foundry para onde ir, a chamada de verdade é que decide."""
        return self._nuvem_disponivel() or self._local is None

    def estado(self) -> dict[str, Any]:
        """Estado para a interface: qual motor respondeu por último e se a nuvem está no ar."""
        return {
            "motor": self.ultimo_motor,
            "modelo_local": self._modelo_local,
            "nuvem_online": self._nuvem_online is True,
            "preferido": NOME_LOCAL if self._preferir_local else NOME_NUVEM,
        }

    def definir_nuvem(self, nuvem: InferenceEngine) -> None:
        """Troca o motor de nuvem sem reiniciar (ex.: depois de salvar a chave do Gemini)."""
        self._nuvem = nuvem
        self._ultimo_erro_nuvem = None
        self._nuvem_online = None

    def definir_preferir_local(self, preferir_local: bool) -> None:
        """Troca o motor principal sem reiniciar. Até a próxima resposta, vale o escolhido."""
        self._preferir_local = preferir_local
        self.ultimo_motor = None

    def _marcar_nuvem_fora(self) -> None:
        self._nuvem_online = False
        self._verificado_em = self._relogio()

    def _chamar_nuvem(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float,
        max_tokens: int,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Chama a nuvem; se o modelo estiver sobrecarregado, ausente ou sem cota, tenta outro."""
        modelos = [model, *(m for m in self._modelos_reserva if m != model)]
        for posicao, modelo in enumerate(modelos[:MAX_TENTATIVAS_NUVEM]):
            try:
                resposta: dict[str, Any] = self._nuvem.generate(
                    messages, model=modelo, temperature=temperature, max_tokens=max_tokens, **kwargs
                )
            except Exception as exc:
                ultima = posicao + 1 >= min(len(modelos), MAX_TENTATIVAS_NUVEM)
                if ultima or not deve_tentar_outro_modelo(exc):
                    raise
                _log.warning(
                    "O modelo %s falhou (%s); tentando %s.",
                    modelo,
                    type(exc).__name__,
                    modelos[posicao + 1],
                )
                self._nuvem_falhou(exc)
                continue
            if posicao > 0:
                _log.info("A nuvem respondeu com o modelo %s no lugar de %s.", modelo, model)
            return resposta
        raise ErroSemMotor(MENSAGEM_SEM_MOTOR)  # inalcançável: o laço devolve ou levanta

    def generate(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> dict[str, Any]:
        model = self._traduzir(model)
        if self._preferir_local:
            return self._generate_local_primeiro(
                messages, model=model, temperature=temperature, max_tokens=max_tokens, **kwargs
            )
        if self._tentar_nuvem():
            try:
                resposta = self._chamar_nuvem(
                    messages, model=model, temperature=temperature, max_tokens=max_tokens, **kwargs
                )
                self.ultimo_motor = NOME_NUVEM
                return {**resposta, "motor": NOME_NUVEM}
            except Exception as exc:
                self._nuvem_falhou(exc)
                if not e_falha_recuperavel(exc):
                    raise
                self._marcar_nuvem_fora()
        return self._gerar_local(messages, temperature=temperature, max_tokens=max_tokens, **kwargs)

    def _generate_local_primeiro(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float,
        max_tokens: int,
        **kwargs: Any,
    ) -> dict[str, Any]:
        if self._obter_local() is not None:
            try:
                return self._gerar_local(
                    messages, temperature=temperature, max_tokens=max_tokens, **kwargs
                )
            except ErroSemMotor:
                pass
        if self._tentar_nuvem():
            try:
                resposta = self._chamar_nuvem(
                    messages, model=model, temperature=temperature, max_tokens=max_tokens, **kwargs
                )
            except Exception as exc:
                self._nuvem_falhou(exc)
                if not e_falha_recuperavel(exc):
                    raise
                self._marcar_nuvem_fora()
            else:
                self.ultimo_motor = NOME_NUVEM
                return {**resposta, "motor": NOME_NUVEM}
        raise self._erro_sem_motor()

    def gerar_sem_nuvem_de_reserva(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Para conteúdo de terceiros (e-mail, Teams, reunião, documento).

        Com o Foundry Local como principal, só ele responde: se cair, falha com `ErroSemMotor`
        e o conteúdo não sai da máquina. Com a nuvem como principal, é a escolha do usuário.
        """
        if not self._preferir_local:
            return self.generate(
                messages, model=model, temperature=temperature, max_tokens=max_tokens, **kwargs
            )
        return self._gerar_local(messages, temperature=temperature, max_tokens=max_tokens, **kwargs)

    def _gerar_local(
        self,
        messages: Sequence[Message],
        *,
        temperature: float,
        max_tokens: int,
        **kwargs: Any,
    ) -> dict[str, Any]:
        local = self._motor_local()
        try:
            resposta = local.generate(
                messages,
                model=self._modelo_local,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            )
        except Exception as exc:
            if not e_falha_recuperavel(exc):
                raise
            raise self._erro_sem_motor() from exc
        self.ultimo_motor = NOME_LOCAL
        return {**resposta, "motor": NOME_LOCAL}

    async def stream(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        model = self._traduzir(model)
        if self._preferir_local:
            local_preferido = await asyncio.to_thread(self._obter_local)
            if local_preferido is not None:
                primeiro = True
                try:
                    async for pedaco in local_preferido.stream(
                        messages,
                        model=self._modelo_local,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        **kwargs,
                    ):
                        primeiro = False
                        yield pedaco
                    self.ultimo_motor = NOME_LOCAL
                    return
                except Exception as exc:
                    if not e_falha_recuperavel(exc) or not primeiro:
                        raise
            if await asyncio.to_thread(self._tentar_nuvem):
                try:
                    async for pedaco in self._nuvem.stream(
                        messages,
                        model=model,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        **kwargs,
                    ):
                        yield pedaco
                    self.ultimo_motor = NOME_NUVEM
                    return
                except Exception as exc:
                    self._nuvem_falhou(exc)
                    if not e_falha_recuperavel(exc):
                        raise
                    self._marcar_nuvem_fora()
            raise self._erro_sem_motor()
        if await asyncio.to_thread(self._tentar_nuvem):
            try:
                primeiro = True
                async for pedaco in self._nuvem.stream(
                    messages, model=model, temperature=temperature, max_tokens=max_tokens, **kwargs
                ):
                    primeiro = False
                    yield pedaco
                self.ultimo_motor = NOME_NUVEM
                return
            except Exception as exc:
                self._nuvem_falhou(exc)
                if not e_falha_recuperavel(exc) or not primeiro:
                    raise
                self._marcar_nuvem_fora()
        local = await asyncio.to_thread(self._motor_local)
        try:
            async for pedaco in local.stream(
                messages,
                model=self._modelo_local,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            ):
                yield pedaco
        except Exception as exc:
            if not e_falha_recuperavel(exc):
                raise
            raise self._erro_sem_motor() from exc
        self.ultimo_motor = NOME_LOCAL

    def _motor_local(self) -> InferenceEngine:
        local = self._obter_local()
        if local is None:
            raise self._erro_sem_motor()
        return local

    def definir_modelo_nuvem(self, modelo: str) -> None:
        """Troca o modelo da nuvem anunciado (usado pela escolha do mais rápido).

        Pedidos que ainda trazem o nome antigo (tela aberta antes da troca) passam a usar o novo.
        """
        antigo = self._modelo_nuvem
        if antigo and antigo != modelo:
            self._substituicoes = {
                velho: (modelo if novo == antigo else novo)
                for velho, novo in self._substituicoes.items()
            }
            self._substituicoes[antigo] = modelo
        self._substituicoes.pop(modelo, None)
        self._modelo_nuvem = modelo

    def definir_ao_falhar_nuvem(self, aviso: Callable[[], None]) -> None:
        """Registra quem é avisado quando uma chamada à nuvem falha."""
        self._ao_falhar_nuvem = aviso

    def list_models(self) -> list[str]:
        """Modelos da nuvem e do Foundry, sempre juntos.

        O servidor do OpenJarvis só passa pelo roteador se o modelo pedido for anunciado aqui;
        senão ele chama a nuvem direto e o fallback para o Foundry não acontece.
        """
        try:
            modelos: list[str] = list(self._nuvem.list_models())
        except Exception:
            modelos = []
        # Sem chave ou sem rede a nuvem não lista nada; o modelo configurado continua anunciado,
        # senão a tela fica sem modelo para escolher e o chat não deixa nem enviar.
        # O modelo escolhido vai sempre na frente: é o primeiro que a tela seleciona.
        if self._modelo_nuvem:
            modelos = [m for m in modelos if m != self._modelo_nuvem]
            modelos.insert(0, self._modelo_nuvem)
        if self._local is not None:
            try:
                locais = list(self._local.list_models())
            except Exception:
                locais = []
            modelos.extend(m for m in locais if m not in modelos)
        return modelos

    def health(self) -> bool:
        return self._nuvem_disponivel() or (self._local is not None and self._local.health())
