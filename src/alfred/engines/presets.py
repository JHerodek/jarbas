"""Presets de motor: trocar de motor é só mudar a configuração.

`gemini` é o motor padrão. `claude` fica desligado até o modelo ser liberado:
sem modelo, `resolver` recusa com mensagem clara. Os dois usam o motor de nuvem
do OpenJarvis, que escolhe o provedor pelo nome do modelo.

Fora deste pacote nenhum código cita um motor específico.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from openjarvis.engine._stubs import InferenceEngine
from openjarvis.engine.cloud import CloudEngine


@dataclass(frozen=True)
class Preset:
    """Descrição de um motor: nome, modelo padrão (None = não liberado) e variável da chave."""

    nome: str
    modelo_padrao: str | None
    variavel_chave: str


PRESETS: dict[str, Preset] = {
    # Alias do Google que acompanha o Flash vigente. Nomes fixos (ex.: 2.5-flash) são aposentados
    # para contas novas e passam a dar 404. O app mede e usa o mais rápido (modelo_rapido).
    "gemini": Preset("gemini", "gemini-flash-lite-latest", "GEMINI_API_KEY"),
    # Desligado: o modelo [PREENCHER] entra quando for liberado.
    "claude": Preset("claude", None, "ANTHROPIC_API_KEY"),
}


class ErroPreset(Exception):
    """Motor desconhecido, sem modelo liberado ou sem chave. A mensagem é para o usuário."""


class ErroChaveAusente(ErroPreset):
    """O preset existe e tem modelo, mas falta a chave. Guarda nome e modelo para o app subir."""

    def __init__(self, mensagem: str, *, nome: str, modelo: str) -> None:
        super().__init__(mensagem)
        self.nome = nome
        self.modelo = modelo


@dataclass(frozen=True)
class MotorResolvido:
    """Motor pronto para uso: nome, modelo e chave (nunca exibida)."""

    nome: str
    modelo: str
    variavel_chave: str
    chave: str = field(repr=False)


def _chave(
    variavel: str,
    ambiente: Mapping[str, str],
    guardado: Mapping[str, str] | None,
) -> str | None:
    for valor in (ambiente.get(variavel), (guardado or {}).get(variavel)):
        if valor and valor.strip():
            return valor.strip()
    return None


def resolver(
    nome: str,
    *,
    modelo: str | None = None,
    ambiente: Mapping[str, str] | None = None,
    guardado: Mapping[str, str] | None = None,
) -> MotorResolvido:
    """Resolve um preset. `modelo` explícito tem prioridade sobre o padrão do preset."""
    preset = PRESETS.get(nome)
    if preset is None:
        raise ErroPreset(f"Motor desconhecido: {nome}.")

    modelo_final = modelo or preset.modelo_padrao
    if modelo_final is None:
        raise ErroPreset(f"O modelo do motor {nome} ainda não foi liberado.")

    fontes = os.environ if ambiente is None else ambiente
    chave = _chave(preset.variavel_chave, fontes, guardado)
    if chave is None:
        raise ErroChaveAusente(
            f"Falta a chave {preset.variavel_chave}. Defina a variável de ambiente "
            f"{preset.variavel_chave} ou informe a chave na tela de configurações "
            "e rode `alfred` de novo.",
            nome=nome,
            modelo=modelo_final,
        )
    return MotorResolvido(nome, modelo_final, preset.variavel_chave, chave)


def preparar_ambiente(resolvido: MotorResolvido) -> None:
    """Coloca a chave no ambiente, onde o motor de nuvem do OpenJarvis a lê ao iniciar."""
    os.environ[resolvido.variavel_chave] = resolvido.chave


# Sem limite, um modelo do Google sobrecarregado deixa o chat esperando sem fim.
TIMEOUT_GOOGLE_MS = 45_000
# O `google-genai` 3.x usa a API estável (`v1`) por padrão, onde aliases como
# `gemini-flash-lite-latest` e os modelos preview não existem (erro 404). O `v1beta` os tem.
VERSAO_API_GOOGLE = "v1beta"


def criar_motor_nuvem() -> InferenceEngine:
    """Motor de nuvem do OpenJarvis. Deve ser criado depois de `preparar_ambiente`."""
    motor = CloudEngine()
    if getattr(motor, "_google_client", None) is not None:
        # O OpenJarvis cria o cliente do Google sem limite de tempo: recria-o com um.
        from google import genai
        from google.genai import types

        chave = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        motor._google_client = genai.Client(
            api_key=chave,
            http_options=types.HttpOptions(
                timeout=TIMEOUT_GOOGLE_MS, api_version=VERSAO_API_GOOGLE
            ),
        )
    return motor
