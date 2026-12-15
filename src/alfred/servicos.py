"""Serviços do Alfred montados sob demanda para o app (F7-T01).

`Servicos` guarda a pasta de dados e cria cada recurso (conectores, canal, portão, telemetria,
fila e roteador) na primeira vez que alguém pede. Os recursos de navegador compartilham um único
perfil Playwright. Nos testes, `fabricas` troca um recurso por um falso, pelo nome.

`integracao_ligada` lê o banco a cada chamada: ligar ou desligar na tela vale sem reiniciar.
"""

from __future__ import annotations

import logging
import shutil
import sqlite3
import threading
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, TypeVar

from openjarvis.engine._stubs import InferenceEngine

from alfred.browser.profile import PerfilNavegador
from alfred.channels import CanalWhatsApp
from alfred.configuracoes import INTEGRACOES_VALIDAS, PREFIXO_INTEGRACAO
from alfred.connectors.onedrive_folder import PastaOneDrive
from alfred.connectors.outlook_calendar_web import OutlookCalendarWebConnector
from alfred.connectors.outlook_web import OutlookWebConnector
from alfred.connectors.teams_transcripts import TeamsTranscriptsConnector
from alfred.connectors.teams_web import TeamsWebConnector
from alfred.connectors.whatsapp_store import ligar_ao_canal
from alfred.engines.foundry import MODELO_PADRAO as MODELO_LOCAL
from alfred.engines.foundry import ErroFoundry, FoundryEngine
from alfred.engines.modelo_rapido import MODELOS_GEMINI
from alfred.engines.offline_queue import FilaOffline
from alfred.engines.presets import criar_motor_nuvem
from alfred.engines.router import RoteadorMotores, sonda_padrao
from alfred.programas import Programa, descobrir_instalados, juntar_programas, ler_programas
from alfred.storage.db import abrir, caminho_banco, ler_settings
from alfred.storage.migrate import migrar
from alfred.telemetry import Telemetria
from alfred.tools import PortaoConfirmacao
from alfred.tools.catalogo import criar_catalogo
from alfred.tools.comum import INTEGRACAO_WHATSAPP

_T = TypeVar("_T")


def _motor_local_ou_none() -> FoundryEngine | None:
    """Foundry Local se estiver instalado e no ar; caso contrário, None (modo só online)."""
    try:
        return FoundryEngine()
    except ErroFoundry:
        return None


_log = logging.getLogger(__name__)

MENSAGEM_WHATSAPP_SEM_NODE = (
    "O Node.js que acompanha o Alfred não foi encontrado, então a ponte do WhatsApp não sobe. "
    "Reinstale o Alfred."
)
MENSAGEM_WHATSAPP_NAO_SUBIU = (
    "Não foi possível conectar ao WhatsApp. Confira a instalação da bridge e pareie de novo."
)


class Servicos:
    """Recursos do app, criados na primeira vez que são pedidos e reaproveitados depois."""

    def __init__(
        self,
        pasta: Path,
        *,
        fabricas: Mapping[str, Callable[[], Any]] | None = None,
    ) -> None:
        self._pasta = pasta
        self._fabricas: dict[str, Callable[[], Any]] = dict(fabricas or {})
        self._criados: dict[str, Any] = {}
        self._whatsapp_ligado = False
        self._handler_whatsapp = False
        self._erro_whatsapp: str | None = None
        # RLock: um recurso pode pedir outro durante a criação (ex.: conector pede o perfil).
        self._trava = threading.RLock()
        # Migrar o banco é caro (varre o pacote de migrações) e duas conexões migrando juntas
        # na primeira vez disputam as mesmas tabelas: só a primeira migra, as outras esperam.
        self._trava_migracao = threading.Lock()
        self._banco_migrado = False

    @property
    def pasta(self) -> Path:
        return self._pasta

    def _obter(self, nome: str, construir: Callable[[], _T]) -> _T:
        with self._trava:
            if nome not in self._criados:
                fabrica = self._fabricas.get(nome, construir)
                self._criados[nome] = fabrica()
            resultado: _T = self._criados[nome]
            return resultado

    # Banco e configurações -------------------------------------------------------------

    def abrir_conexao(self) -> sqlite3.Connection:
        """Conexão nova com o banco do Alfred, já migrado. Quem chama fecha."""
        conexao = abrir(caminho_banco(self._pasta))
        self._migrar_uma_vez(conexao)
        return conexao

    def _migrar_uma_vez(self, conexao: sqlite3.Connection) -> None:
        with self._trava_migracao:
            if self._banco_migrado and self._banco_tem_conteudo():
                return
            migrar(conexao)
            self._banco_migrado = True

    def _banco_tem_conteudo(self) -> bool:
        """O SQLite cria o arquivo vazio ao conectar: banco apagado e recriado tem 0 bytes."""
        try:
            return caminho_banco(self._pasta).stat().st_size > 0
        except OSError:
            return False

    def configuracoes_guardadas(self) -> dict[str, str]:
        """Tabela `settings` lida agora."""
        conexao = self.abrir_conexao()
        try:
            return ler_settings(conexao)
        finally:
            conexao.close()

    def integracao_ligada(self, nome: str) -> bool:
        """Se a integração está ligada na tela de configurações, lido do banco nesta chamada."""
        if nome not in INTEGRACOES_VALIDAS:
            raise ValueError(f"Integração desconhecida: {nome}")
        return self.configuracoes_guardadas().get(f"{PREFIXO_INTEGRACAO}{nome}") == "1"

    # Navegador: um único perfil para todos os conectores --------------------------------

    def perfil_navegador(self) -> PerfilNavegador:
        return self._obter("perfil", lambda: PerfilNavegador(self._pasta / "browser-profile"))

    def conector_outlook(self) -> OutlookWebConnector:
        return self._obter("outlook", lambda: OutlookWebConnector(self.perfil_navegador()))

    def agenda(self) -> OutlookCalendarWebConnector:
        return self._obter("agenda", lambda: OutlookCalendarWebConnector(self.perfil_navegador()))

    def teams(self) -> TeamsWebConnector:
        return self._obter("teams", lambda: TeamsWebConnector(self.perfil_navegador()))

    def transcricoes(self) -> TeamsTranscriptsConnector:
        return self._obter(
            "transcricoes",
            lambda: TeamsTranscriptsConnector(
                self.perfil_navegador(), pasta_destino=self._pasta / "transcricoes"
            ),
        )

    # Arquivos, canal, portão, telemetria e fila -----------------------------------------

    def programas_permitidos(self) -> list[Programa]:
        """Programas que o Alfred pode abrir: os cadastrados e os instalados no Windows."""
        cadastrados = ler_programas(self.configuracoes_guardadas())
        return juntar_programas(cadastrados, descobrir_instalados())

    def pasta_onedrive(self) -> PastaOneDrive | None:
        """Pasta do OneDrive guardada na configuração, ou None se não houver.

        Não fica em cache: a pasta é lida do banco a cada chamada, então trocar a
        configuração vale sem reiniciar o app.
        """
        if (fabrica := self._fabricas.get("onedrive")) is not None:
            pasta: PastaOneDrive | None = fabrica()
            return pasta
        caminho = self.configuracoes_guardadas().get("pasta_onedrive")
        return PastaOneDrive(Path(caminho)) if caminho else None

    def canal_whatsapp(self) -> CanalWhatsApp:
        return self._obter("whatsapp", lambda: CanalWhatsApp(self._pasta / "whatsapp-auth"))

    def sincronizar_whatsapp(self) -> None:
        """Sobe o canal quando a integração WhatsApp está ligada e desce quando é desligada.

        Chamado na subida do app e quando uma integração muda. Tenta subir uma vez por
        ligação; a falha fica em `erro_whatsapp` (mensagem em pt-BR).
        """
        with self._trava:
            ligado = self.integracao_ligada(INTEGRACAO_WHATSAPP)
            if ligado and not self._whatsapp_ligado:
                self._whatsapp_ligado = True
                self._erro_whatsapp = None
                acao = "subir"
            elif not ligado and self._whatsapp_ligado:
                self._whatsapp_ligado = False
                self._erro_whatsapp = None
                acao = "descer"
            else:
                return
            canal = self.canal_whatsapp()
            registrar = acao == "subir" and not self._handler_whatsapp
            if acao == "subir":
                self._handler_whatsapp = True
        # Fora da trava: subir o canal pode levar segundos e não deve prender os outros recursos.
        if registrar:
            ligar_ao_canal(
                canal,
                self.abrir_conexao_entre_threads(),
                permitido=lambda: self.integracao_ligada(INTEGRACAO_WHATSAPP),
            )
        if acao == "descer":
            # Se a desconexão falhar, o canal já não está em uso: nada a mostrar.
            try:
                canal.disconnect()
            except Exception:
                pass
            return
        try:
            canal.connect()
        except Exception:
            _log.exception("A ponte do WhatsApp não subiu.")
            with self._trava:
                self._erro_whatsapp = MENSAGEM_WHATSAPP_NAO_SUBIU
            return
        # O canal do OpenJarvis não levanta exceção: marca o status como erro e segue.
        if canal.status().value == "error":
            _log.error(
                "A ponte do WhatsApp terminou em erro (node no PATH: %s).", shutil.which("node")
            )
            with self._trava:
                self._erro_whatsapp = (
                    MENSAGEM_WHATSAPP_SEM_NODE
                    if shutil.which("node") is None
                    else MENSAGEM_WHATSAPP_NAO_SUBIU
                )

    def canal_whatsapp_em_uso(self) -> CanalWhatsApp | None:
        """O canal, se ele já está no ar; não sobe nem desce nada (para a tela de pareamento)."""
        if not self._whatsapp_ligado or self._erro_whatsapp is not None:
            return None
        return self.canal_whatsapp()

    def canal_whatsapp_ativo(self) -> CanalWhatsApp | None:
        """O canal, se a integração está ligada e o canal subiu; senão None."""
        self.sincronizar_whatsapp()
        if not self._whatsapp_ligado or self._erro_whatsapp is not None:
            return None
        return self.canal_whatsapp()

    def erro_whatsapp(self) -> str | None:
        return self._erro_whatsapp

    def abrir_conexao_entre_threads(self) -> sqlite3.Connection:
        """Conexão usada pelo canal, que recebe mensagens em outra thread. Quem chama fecha."""
        conexao = abrir(caminho_banco(self._pasta), entre_threads=True)
        self._migrar_uma_vez(conexao)
        return conexao

    def portao(self) -> PortaoConfirmacao:
        """Portão com a lista fechada do Alfred, ligada a estes serviços."""
        return self._obter("portao", lambda: PortaoConfirmacao(criar_catalogo(self)))

    def telemetria(self) -> Telemetria:
        return self._obter("telemetria", Telemetria)

    def fila(self) -> FilaOffline:
        """Fila offline sobre uma conexão compartilhada (o app roda rotas em várias threads)."""

        def construir() -> FilaOffline:
            conexao = abrir(caminho_banco(self._pasta), entre_threads=True)
            migrar(conexao)
            return FilaOffline(conexao)

        return self._obter("fila", construir)

    def roteador(
        self,
        *,
        preferir_local: bool,
        modelo_nuvem: str | None = None,
        nuvem: InferenceEngine | None = None,
        sonda: Callable[[], bool] | None = None,
    ) -> RoteadorMotores:
        """Roteador de motores, criado uma vez (depois de `preparar_ambiente`) e reaproveitado.

        `preferir_local` vale só na primeira criação: o motor escolhido na tela fica no início.
        `preferir_local=True` põe o Foundry Local como principal (com a nuvem de reserva).
        """
        return self._obter(
            "roteador",
            lambda: RoteadorMotores(
                nuvem or criar_motor_nuvem(),
                # O Foundry é procurado quando precisa (e de novo se ainda não estava no ar).
                None,
                modelo_local=MODELO_LOCAL,
                fabrica_local=_motor_local_ou_none,
                modelos_reserva=MODELOS_GEMINI,
                preferir_local=preferir_local,
                modelo_nuvem=modelo_nuvem,
                sonda=sonda or sonda_padrao,
            ),
        )
