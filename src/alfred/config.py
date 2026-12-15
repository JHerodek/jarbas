"""Configuração do Alfred: pasta de dados, configuração do usuário e chave do Gemini.

Tudo que é sensível (sessões, banco, chave) fica fora do repositório. A chave do
Gemini vem de `GEMINI_API_KEY` (ambiente) ou da tabela `settings` (SQLite local),
nunca de arquivo versionado, e nunca é escrita em log.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import platformdirs

NOME_PASTA_DADOS = "Alfred"
SUBPASTAS_DADOS: tuple[str, ...] = ("browser-profile", "whatsapp-auth", "logs")
VARIAVEL_CHAVE_GEMINI = "GEMINI_API_KEY"


def pasta_dados(*, sistema: str | None = None, appdata: str | None = None) -> Path:
    """Devolve a pasta de dados do Alfred.

    No Windows (`os.name == "nt"`), é `%APPDATA%\\Alfred`. Nos demais sistemas,
    usa `platformdirs`, só para permitir testes fora do Windows.
    Os parâmetros existem para teste; em uso normal ficam vazios.
    """
    sistema_atual = sistema if sistema is not None else os.name
    if sistema_atual == "nt":
        base = appdata if appdata is not None else os.environ.get("APPDATA")
        if base:
            return Path(base) / NOME_PASTA_DADOS
        return Path.home() / "AppData" / "Roaming" / NOME_PASTA_DADOS
    return Path(platformdirs.user_data_dir(NOME_PASTA_DADOS, appauthor=False))


def criar_pastas(dados: Path) -> None:
    """Cria a pasta de dados e as subpastas `browser-profile`, `whatsapp-auth` e `logs`."""
    for subpasta in SUBPASTAS_DADOS:
        (dados / subpasta).mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class Integracoes:
    """Integrações ligadas ou desligadas. Todas começam desligadas."""

    outlook_web: bool = False
    teams_web: bool = False
    whatsapp_baileys: bool = False
    onedrive_folder: bool = False


@dataclass
class ConfiguracaoAlfred:
    """Configuração do usuário. Os padrões são os da tarefa F1-T02."""

    # Foundry Local é o padrão (offline); a tela escolhe o principal, e o outro vira reserva.
    motor_ativo: str = "gemini"
    modelos: dict[str, str] = field(
        default_factory=lambda: {"gemini": "gemini-flash-lite-latest", "foundry": "qwen3-4b"}
    )
    pasta_onedrive: str | None = None
    integracoes: Integracoes = field(default_factory=Integracoes)


def chave_gemini(
    ambiente: Mapping[str, str] | None = None,
    guardado: Mapping[str, str] | None = None,
) -> str | None:
    """Devolve a chave do Gemini, ou `None` se não houver nenhuma.

    A variável de ambiente `GEMINI_API_KEY` tem prioridade sobre a tabela `settings`
    (`guardado`). Valor só com espaços conta como ausente. `ambiente` padrão é `os.environ`.
    """
    fontes = os.environ if ambiente is None else ambiente
    for valor in (fontes.get(VARIAVEL_CHAVE_GEMINI), (guardado or {}).get(VARIAVEL_CHAVE_GEMINI)):
        if valor and valor.strip():
            return valor.strip()
    return None
