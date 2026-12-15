"""Perfil persistente do Chromium do Alfred e login assistido."""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import BrowserContext, Page, async_playwright
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from alfred.browser.errors import ErroNavegador, LoginRequiredError
from alfred.browser.selectors.microsoft import HOSTS_APP_MICROSOFT, HOSTS_LOGIN_MICROSOFT

_log = logging.getLogger(__name__)

TEMPO_LIMITE_PADRAO_MS = 30_000
TEMPO_LOGIN_PADRAO_MS = 300_000
# Sem esses limites, um Chromium ou um driver que não responde deixava o login "aguardando" para
# sempre, sem janela e sem erro. Agora cada etapa que pode travar tem o seu prazo.
TEMPO_ESPERA_PERFIL_SEGUNDOS = 20.0
TEMPO_PARTIDA_DO_DRIVER_SEGUNDOS = 60.0
TEMPO_LANCAR_CHROMIUM_MS = 60_000
# Login concluído = a página ficou num endereço do app (não do login) por este tempo, depois de ter
# passado pelo login. Sem passar pelo login (sessão já válida), vale o tempo maior.
ESTABILIDADE_APOS_LOGIN_SEGUNDOS = 5.0
ESTABILIDADE_SEM_LOGIN_SEGUNDOS = 20.0
INTERVALO_DE_CONFERENCIA_SEGUNDOS = 0.5

PreparaContexto = Callable[[BrowserContext], Awaitable[None]]

MENSAGEM_PAGINA_NAO_ABRIU = "Não consegui abrir a página. Confira a internet e tente de novo."
MENSAGEM_NAVEGADOR_OCUPADO = (
    "O navegador do Alfred está ocupado com outra tarefa. Espere um instante e tente de novo."
)
MENSAGEM_NAVEGADOR_NAO_RESPONDEU = (
    "O navegador do Alfred não respondeu a tempo. Feche janelas do Chromium que tenham ficado "
    "abertas e tente de novo."
)

# Uma trava por pasta de perfil: o Chromium não deixa dois processos usarem o mesmo perfil, e
# as ferramentas rodam em threads (e laços) diferentes. Trava de thread, não de asyncio.
_TRAVAS_DE_PERFIL: dict[str, threading.Lock] = {}
_TRAVA_DO_REGISTRO = threading.Lock()


def _trava_do_perfil(pasta: Path) -> threading.Lock:
    chave = str(pasta.resolve())
    with _TRAVA_DO_REGISTRO:
        return _TRAVAS_DE_PERFIL.setdefault(chave, threading.Lock())


def url_de_login(url: str, hosts_login: Sequence[str] = HOSTS_LOGIN_MICROSOFT) -> bool:
    """Diz se a URL aponta para a tela de login de um dos hosts informados."""
    host = urlsplit(url).hostname or ""
    return host.lower() in {h.lower() for h in hosts_login}


async def garantir_sessao(pagina: Page, hosts_login: Sequence[str] = HOSTS_LOGIN_MICROSOFT) -> None:
    """Lança `LoginRequiredError` se a página atual está numa tela de login.

    Usar depois de cada navegação dentro de uma mesma sessão, porque a Microsoft
    pode redirecionar para o login no meio da leitura.
    """
    if url_de_login(pagina.url, hosts_login):
        raise LoginRequiredError()


class PerfilNavegador:
    """Contexto persistente do Chromium, guardado na pasta de dados do Alfred.

    `executavel` e `argumentos` são opcionais: em uso normal o Playwright usa o
    Chromium que ele instalou. `preparar_contexto` roda logo após abrir o contexto
    (usado pelos testes para interceptar páginas; pode servir para bloquear recursos).
    """

    def __init__(
        self,
        pasta: Path,
        *,
        executavel: str | None = None,
        argumentos: Sequence[str] = (),
        preparar_contexto: PreparaContexto | None = None,
    ) -> None:
        self._pasta = pasta
        self._executavel = executavel
        self._argumentos = list(argumentos)
        self._preparar = preparar_contexto

    @property
    def pasta(self) -> Path:
        return self._pasta

    @asynccontextmanager
    async def abrir(self, *, visivel: bool = False) -> AsyncIterator[BrowserContext]:
        """Abre o contexto persistente. `visivel=False` roda em segundo plano."""
        self._pasta.mkdir(parents=True, exist_ok=True)
        trava = _trava_do_perfil(self._pasta)
        # Espera fora do laço de eventos, para não travar quem usa o mesmo laço.
        conseguiu = await asyncio.to_thread(trava.acquire, True, TEMPO_ESPERA_PERFIL_SEGUNDOS)
        if not conseguiu:
            _log.warning(
                "O perfil do navegador seguiu ocupado por %s s; desisto desta abertura.",
                TEMPO_ESPERA_PERFIL_SEGUNDOS,
            )
            raise ErroNavegador(MENSAGEM_NAVEGADOR_OCUPADO)
        try:
            async with self._abrir_sem_trava(visivel) as contexto:
                yield contexto
        finally:
            trava.release()

    @asynccontextmanager
    async def _abrir_sem_trava(self, visivel: bool) -> AsyncIterator[BrowserContext]:
        _log.info("Abrindo o Chromium (janela visível: %s).", visivel)
        gerenciador = async_playwright()
        try:
            playwright = await asyncio.wait_for(
                gerenciador.__aenter__(), timeout=TEMPO_PARTIDA_DO_DRIVER_SEGUNDOS
            )
        except TimeoutError as erro:
            _log.error(
                "O driver do Playwright não iniciou em %s s.", TEMPO_PARTIDA_DO_DRIVER_SEGUNDOS
            )
            raise ErroNavegador(MENSAGEM_NAVEGADOR_NAO_RESPONDEU) from erro
        try:
            try:
                contexto = await playwright.chromium.launch_persistent_context(
                    user_data_dir=str(self._pasta),
                    headless=not visivel,
                    executable_path=self._executavel,
                    args=self._argumentos,
                    timeout=TEMPO_LANCAR_CHROMIUM_MS,
                )
            except PlaywrightTimeoutError as erro:
                _log.error("O Chromium não abriu em %s ms.", TEMPO_LANCAR_CHROMIUM_MS)
                raise ErroNavegador(MENSAGEM_NAVEGADOR_NAO_RESPONDEU) from erro
            except PlaywrightError as erro:
                raise ErroNavegador(
                    "Não foi possível abrir o navegador do Alfred. Verifique a instalação."
                ) from erro
            _log.info("Chromium aberto.")
            try:
                if self._preparar is not None:
                    await self._preparar(contexto)
                yield contexto
            finally:
                await contexto.close()
        finally:
            await gerenciador.__aexit__(None, None, None)

    async def login_assistido(
        self,
        url: str,
        *,
        hosts_login: Sequence[str] = HOSTS_LOGIN_MICROSOFT,
        hosts_app: Sequence[str] = HOSTS_APP_MICROSOFT,
        tempo_limite_ms: int = TEMPO_LOGIN_PADRAO_MS,
        visivel: bool = True,
        estabilidade_apos_login_s: float = ESTABILIDADE_APOS_LOGIN_SEGUNDOS,
        estabilidade_sem_login_s: float = ESTABILIDADE_SEM_LOGIN_SEGUNDOS,
    ) -> None:
        """Abre o navegador visível em `url` e espera o usuário entrar.

        Não basta a página "não estar no login": a Microsoft abre o app e só depois manda para o
        login, e o navegador fechava na hora, antes de o usuário digitar. O login só conta como
        concluído quando a página está num endereço do app e assim fica por alguns segundos, depois
        de ter passado pelo login (ou por mais tempo, se a sessão já valia). Não preenche usuário
        nem senha: quem digita é o usuário. `visivel=False` existe só para os testes.
        """
        apps = {h.lower() for h in hosts_app}
        async with self.abrir(visivel=visivel) as contexto:
            pagina = await contexto.new_page()
            try:
                await pagina.goto(url, timeout=TEMPO_LIMITE_PADRAO_MS)
            except PlaywrightTimeoutError as erro:
                raise ErroNavegador(MENSAGEM_PAGINA_NAO_ABRIU) from erro
            except PlaywrightError as erro:
                raise ErroNavegador("A janela de login foi fechada antes de terminar.") from erro
            _log.info("Página aberta em %s; esperando você entrar.", urlsplit(pagina.url).hostname)
            limite = time.monotonic() + tempo_limite_ms / 1000
            passou_pelo_login = False
            estavel_desde: float | None = None
            while True:
                agora = time.monotonic()
                if agora >= limite:
                    raise LoginRequiredError(
                        "O tempo para entrar na conta acabou. Tente o login de novo."
                    )
                if pagina.is_closed():
                    raise ErroNavegador("A janela de login foi fechada antes de terminar.")
                host = (urlsplit(pagina.url).hostname or "").lower()
                if url_de_login(pagina.url, hosts_login):
                    if not passou_pelo_login:
                        _log.info("A página pediu login; esperando você entrar.")
                    passou_pelo_login = True
                    estavel_desde = None
                elif host in apps:
                    estavel_desde = estavel_desde if estavel_desde is not None else agora
                    precisa = (
                        estabilidade_apos_login_s
                        if passou_pelo_login
                        else (estabilidade_sem_login_s)
                    )
                    if agora - estavel_desde >= precisa:
                        return
                else:
                    # Passo intermediário (verificação em duas etapas, "continuar conectado").
                    estavel_desde = None
                await asyncio.sleep(INTERVALO_DE_CONFERENCIA_SEGUNDOS)

    @asynccontextmanager
    async def pagina_logada(
        self,
        url: str,
        *,
        hosts_login: Sequence[str] = HOSTS_LOGIN_MICROSOFT,
        tempo_limite_ms: int = TEMPO_LIMITE_PADRAO_MS,
    ) -> AsyncIterator[Page]:
        """Abre `url` em segundo plano e confirma que a sessão ainda vale.

        Se o navegador acabar em uma tela de login, lança `LoginRequiredError`.
        """
        async with self.abrir(visivel=False) as contexto:
            pagina = await contexto.new_page()
            try:
                await pagina.goto(url, timeout=tempo_limite_ms)
            except PlaywrightTimeoutError as erro:
                raise ErroNavegador("A página demorou demais para abrir.") from erro
            except PlaywrightError as erro:
                # Sem internet o Chromium recusa a navegação (ERR_INTERNET_DISCONNECTED etc.).
                raise ErroNavegador(MENSAGEM_PAGINA_NAO_ABRIU) from erro
            await garantir_sessao(pagina, hosts_login)
            yield pagina
