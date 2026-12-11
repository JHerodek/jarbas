"""Entrada gráfica do Jarbas: janela Qt com o chat, rodando asyncio via qasync."""

import asyncio
import os
import sqlite3
import sys
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import qasync
from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from jarbas.automations.model import AutomationRepository
from jarbas.automations.runner import AutomationRunner
from jarbas.automations.scheduler import AutomationScheduler
from jarbas.config import Config, ConfigError, ConfigStore
from jarbas.engines.base import EngineUnavailable
from jarbas.engines.claude import ClaudeEngine
from jarbas.engines.gemini import GEMINI_API_KEY_ENV, GeminiEngine
from jarbas.engines.local import LocalEngine
from jarbas.engines.router import EngineRouter
from jarbas.observe.collectors.browser import BrowserHistoryCollector, chrome_history_path
from jarbas.observe.collectors.jarbas_history import JarbasHistoryCollector
from jarbas.observe.collectors.windows_activity import (
    ActiveWindowSource,
    WindowsForegroundSource,
)
from jarbas.observe.runner import NoForegroundSource, ObservationRunner
from jarbas.observe.session import ObservationSession
from jarbas.storage.chat_repository import ChatRepository
from jarbas.storage.db import Database
from jarbas.storage.observe_repository import ObserveRepository
from jarbas.storage.settings_repository import GEMINI_API_KEY, SettingsRepository
from jarbas.tools.basic import build_basic_tools
from jarbas.tools.desktop import DesktopTools, build_desktop_tools
from jarbas.tools.dev import build_dev_tools
from jarbas.tools.files import build_file_tools
from jarbas.tools.registry import ToolRegistry
from jarbas.tools.widgets import build_widget_tools
from jarbas.ui.automations_view import AutomationsController
from jarbas.ui.chat import ChatController, VoiceServices
from jarbas.ui.claude_login import open_claude_login
from jarbas.ui.dispatch import UiDispatcher
from jarbas.ui.observe_view import ObserveController
from jarbas.ui.settings import SettingsController
from jarbas.ui.voice_settings import PREVIEW_TEXT, VoiceSettingsController
from jarbas.ui.widget_panel import WidgetPanelBridge
from jarbas.ui.widget_views import WidgetViewsBridge
from jarbas.voice.capture import VoiceCapture
from jarbas.voice.commands import VoiceRouter
from jarbas.voice.stt import WhisperTranscriber
from jarbas.voice.tts import Speaker, VoiceSelector
from jarbas.voice.wake_word import (
    VOSK_MODEL_DIRNAME,
    WakeWordListener,
    vosk_recognizer_factory,
)
from jarbas.widgets.assembly import build_widget_panel
from jarbas.widgets.panel import WidgetPanel
from jarbas.widgets.pomodoro import PomodoroSettings

DATABASE_FILENAME = "jarbas.sqlite3"

QML_MAIN = Path(__file__).resolve().parent / "ui" / "qml" / "Main.qml"
# No executável (PyInstaller) os dados ficam em `sys._MEIPASS`; no código-fonte, na raiz.
_RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
CONTEXT_FILE = _RESOURCE_ROOT / "specs" / "context.md"
DEFAULT_PERSONA = (
    "Você é Jarbas, um mordomo formal que responde em português do Brasil, "
    "com respostas curtas e humor discreto."
)


def load_persona(path: Path = CONTEXT_FILE) -> str:
    """Lê a persona de `specs/context.md`; se o arquivo não existir, usa o padrão."""
    try:
        text = path.read_text(encoding="utf-8").strip()
    except OSError:
        return DEFAULT_PERSONA
    return text or DEFAULT_PERSONA


def build_registry(
    config: Config,
    panel: WidgetPanel | None = None,
    run_on_ui: Callable[..., Any] | None = None,
) -> ToolRegistry:
    """Registro de ferramentas do Jarbas: arquivos só nas pastas permitidas da configuração.

    Com `panel`, inclui as ferramentas de painel (voz e motores usam o mesmo registro).
    """
    registry = build_basic_tools(ToolRegistry())
    registry = build_file_tools(registry, _folders(config))
    # Busca, edição e terminal (F9-T12); o terminal só existe com shell_enabled.
    registry = build_dev_tools(
        registry,
        _folders(config),
        shell_enabled=config.shell_enabled,
        shell_timeout=config.shell_timeout_seconds,
    )
    if panel is not None:
        registry = build_widget_tools(registry, panel, run_on_ui or _direct_call)
    return registry


def wire_history(
    registry: ToolRegistry, history: JarbasHistoryCollector, dispatcher: UiDispatcher
) -> None:
    """Grava as ações do registro no histórico da observação, sempre na thread da interface.

    Automações e voz chamam o registro em outra thread (`asyncio.to_thread`), mas a conexão
    SQLite só pode ser usada na thread que a criou.
    """

    def record(name: str, ok: bool) -> None:
        dispatcher.call(history.record_action, name, ok)

    registry.add_listener(record)


def _direct_call(fn: Callable[..., Any], *args: Any) -> Any:
    return fn(*args)


def build_engine(
    config: Config,
    persona: str,
    gemini_key: str | None,
    registry: ToolRegistry | None = None,
) -> EngineRouter:
    """Roteador Claude → Gemini → IA local (Foundry Local), conforme o modo da configuração.

    A chave do Gemini sai do ambiente do processo: o Bash do Claude herda o ambiente e não
    deve enxergá-la. O Gemini recebe a chave guardada aqui.
    """
    if registry is None:
        registry = build_registry(config)
    # Claude desligado com o modo `claude` (config editado à mão): abre no automático.
    mode = "auto" if config.engine == "claude" and not config.claude_enabled else config.engine
    return EngineRouter(
        primary=ClaudeEngine(system_prompt=persona, registry=registry, folders=_folders(config)),
        fallback=GeminiEngine(
            system_prompt=persona,
            registry=registry,
            model=config.gemini_model,
            api_key=gemini_key,
        ),
        mode=mode,
        claude_enabled=config.claude_enabled,
        local=LocalEngine(
            system_prompt=persona,
            registry=registry,
            model=config.local_model,
            url=config.local_url,
            history_messages=config.local_history_messages,
        ),
    )


async def warm_up_local(engine: EngineRouter) -> None:
    """Carrega o modelo local antes do primeiro pedido, quando o modo é só a IA local.

    Falha aqui não é erro: o primeiro pedido tenta de novo e mostra o aviso.
    """
    if engine.mode != "gemma" or not isinstance(engine.local, LocalEngine):
        return
    try:
        await engine.local.warm_up()
    except EngineUnavailable:
        return


def build_automations(
    conn: sqlite3.Connection,
    registry: ToolRegistry,
    engine: EngineRouter,
    *,
    env: Mapping[str, str] | None = None,
    clock: Callable[[], datetime] | None = None,
) -> tuple[AutomationScheduler, AutomationsController]:
    """Agendador e controlador da tela de automações, com o mesmo registro e roteador do chat.

    Os passos de automação usam as mesmas ferramentas e os mesmos motores do chat (regra 5
    da constituição). O agendador só dispara depois de `scheduler.start()`.
    """
    runner = AutomationRunner(conn, registry, engine, env=env)
    controller: AutomationsController | None = None

    def refresh(_count: int) -> None:
        if controller is not None:
            controller.refresh()

    if clock is None:
        scheduler = AutomationScheduler(conn, runner, on_runs=refresh)
    else:
        scheduler = AutomationScheduler(conn, runner, clock=clock, on_runs=refresh)
    controller = AutomationsController(AutomationRepository(conn), scheduler, runner)
    return scheduler, controller


def claude_auth_label() -> str:
    """Rótulo de como o Claude se autentica: chave de API no ambiente ou login do Claude Code."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "chave de API (ANTHROPIC_API_KEY)"
    return "login do Claude Code (assinatura)"


def _pomodoro_settings(config: Config) -> PomodoroSettings:
    return PomodoroSettings(
        focus_minutes=config.pomodoro_focus_minutes,
        short_break_minutes=config.pomodoro_short_break_minutes,
        long_break_minutes=config.pomodoro_long_break_minutes,
        focus_before_long_break=config.pomodoro_focus_before_long_break,
    )


def _folders(config: Config) -> list[Path]:
    return [Path(f) for f in config.allowed_folders]


def run() -> int:
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    loop = qasync.QEventLoop(app)
    asyncio.set_event_loop(loop)

    try:
        store = ConfigStore()
        config = store.load()
    except ConfigError as exc:
        print(f"Configuração inválida: {exc}", file=sys.stderr)
        return 1

    database = Database(store.data_dir / DATABASE_FILENAME)
    conn = database.connect()
    database.upgrade(conn)

    def save_mode(mode: str) -> None:
        config.engine = mode  # type: ignore[assignment]  # validado pela tela contra ENGINES
        store.save(config)

    def save_claude_enabled(enabled: bool) -> None:
        config.claude_enabled = enabled
        store.save(config)

    def save_pomodoro(pomodoro: PomodoroSettings) -> None:
        config.pomodoro_focus_minutes = pomodoro.focus_minutes
        config.pomodoro_short_break_minutes = pomodoro.short_break_minutes
        config.pomodoro_long_break_minutes = pomodoro.long_break_minutes
        config.pomodoro_focus_before_long_break = pomodoro.focus_before_long_break
        store.save(config)

    # A chave do Gemini sai do ambiente do processo: o Bash do Claude herda o ambiente.
    env_key = os.environ.pop(GEMINI_API_KEY_ENV, None)
    settings = SettingsRepository(conn)
    gemini_key = settings.get(GEMINI_API_KEY) or env_key
    # Modelos de voz ficam na pasta de dados do usuário, fora do repositório.
    models_dir = store.data_dir / "models"
    selector = VoiceSelector(models_dir, config.tts_voice)
    speaker = Speaker(selector)
    # Um só painel e um só registro: voz e os três motores usam as mesmas ferramentas.
    dispatcher = UiDispatcher()
    panel = build_widget_panel(
        _folders(config),
        conn,
        speaker,
        pomodoro_settings=_pomodoro_settings(config),
    )
    # Uma só sessão de observação: os coletores gravam só por ela (regra da spec de F7).
    observation = ObservationSession(ObserveRepository(conn))
    history = JarbasHistoryCollector(observation)
    registry = build_registry(config, panel, dispatcher.call)
    wire_history(registry, history, dispatcher)
    # Controle do PC (F8): desligado por padrão; sem a configuração, nada disso é registrado.
    desktop: DesktopTools | None = None
    if config.desktop_control_enabled:
        desktop = build_desktop_tools(
            registry,
            _folders(config),
            config.site_aliases,
            marks=settings,
            clock=lambda: datetime.now(UTC),
            engine_name=lambda: engine.last_engine or "",
        )
    widget_bridge = WidgetPanelBridge(panel)
    widget_views = WidgetViewsBridge(panel, save_pomodoro)
    engine = build_engine(config, load_persona(), gemini_key, registry)
    automation_scheduler, automations = build_automations(conn, registry, engine)
    voice_services = VoiceServices(
        transcriber=WhisperTranscriber(models_dir),
        router=VoiceRouter(registry),
        speaker=speaker,
    )
    # Fontes reais só no Windows; nos outros sistemas a janela não é amostrada.
    window_source: ActiveWindowSource = (
        WindowsForegroundSource() if sys.platform == "win32" else NoForegroundSource()
    )
    chrome_file = chrome_history_path()
    browser = (
        BrowserHistoryCollector(observation, chrome_file, store.data_dir / "observe-tmp")
        if chrome_file is not None
        else None
    )
    runner = ObservationRunner(
        observation,
        window_source,
        _folders(config),
        browser=browser,
    )
    observe = ObserveController(
        observation,
        ObserveRepository(conn),
        history=history,
        engine=engine,
        automations=AutomationRepository(conn),
        runner=runner,
    )
    controller = ChatController(
        engine,
        ChatRepository(conn),
        low_power=config.low_power,
        on_mode_changed=save_mode,
        on_claude_enabled_changed=save_claude_enabled,
        voice=voice_services,
        observe=observe.handle_text,
        on_request_start=desktop.control.begin_request if desktop is not None else None,
    )
    # Ferramentas que pedem confirmação (todos os motores) usam o mesmo diálogo da tela.
    registry.set_confirmation(controller.request_confirmation, config.confirm_timeout_seconds)
    # Voz nunca vira shell: o terminal é recusado enquanto um pedido de voz estiver em andamento.
    registry.set_voice_check(lambda: controller.voice_active)

    def save_settings(model: str, key: str) -> None:
        config.gemini_model = model
        store.save(config)
        if key:
            settings.set(GEMINI_API_KEY, key)
        current_key = settings.get(GEMINI_API_KEY)
        if isinstance(engine.fallback, GeminiEngine):
            engine.fallback.configure(model, current_key)

    def save_gemma(model: str) -> None:
        config.local_model = model
        store.save(config)
        if isinstance(engine.local, LocalEngine):
            engine.local.configure(model, config.local_url)

    settings_controller = SettingsController(
        gemini_model=config.gemini_model,
        key_saved=bool(gemini_key),
        claude_auth=claude_auth_label(),
        on_save=save_settings,
        gemma_model=config.local_model,
        on_save_gemma=save_gemma,
        on_claude_login=open_claude_login,
    )

    def save_voice(voice: str) -> None:
        config.tts_voice = voice
        store.save(config)
        selector.voice = voice

    def preview_voice(voice: str) -> None:
        task = asyncio.ensure_future(speaker.say(PREVIEW_TEXT, voice=voice))
        preview_tasks.add(task)  # mantém a tarefa viva até terminar
        task.add_done_callback(preview_tasks.discard)

    preview_tasks: set[asyncio.Future[None]] = set()
    voice_settings = VoiceSettingsController(
        models_dir, config.tts_voice, on_save=save_voice, on_preview=preview_voice
    )
    # Edit, Write e Bash pedem confirmação na tela antes de rodar.
    if isinstance(engine.primary, ClaudeEngine):
        engine.primary.confirm = controller.request_confirmation
    voice = VoiceCapture(talk_key=config.talk_key)
    voice.captureFinished.connect(controller.handleVoiceAudio)
    # Palavra "Jarbas": só com a opção ligada na configuração (microfone sempre aberto).
    wake: WakeWordListener | None = None
    if config.voice_activation == "wake_word":
        wake = WakeWordListener(vosk_recognizer_factory(models_dir / VOSK_MODEL_DIRNAME))
        wake.captureFinished.connect(controller.handleVoiceAudio)

    # Rosto em "escutando" enquanto o microfone grava, pelo botão Falar ou pela palavra "Jarbas".
    def sync_listening() -> None:
        controller.setListening(
            bool(voice.listening) or (wake is not None and bool(wake.listening))
        )

    voice.listeningChanged.connect(sync_listening)
    voice.amplitudeChanged.connect(controller.setMicLevel)
    if wake is not None:
        wake.listeningChanged.connect(sync_listening)
        wake.amplitudeChanged.connect(controller.setMicLevel)
    qml = QQmlApplicationEngine()
    qml.rootContext().setContextProperty("chat", controller)
    qml.rootContext().setContextProperty("settings", settings_controller)
    qml.rootContext().setContextProperty("voice", voice)
    qml.rootContext().setContextProperty("voiceSettings", voice_settings)
    qml.rootContext().setContextProperty("wake", wake)
    qml.rootContext().setContextProperty("widgets", widget_bridge)
    qml.rootContext().setContextProperty("widgetViews", widget_views)
    qml.rootContext().setContextProperty("automations", automations)
    qml.rootContext().setContextProperty("observe", observe)
    qml.load(QUrl.fromLocalFile(str(QML_MAIN)))
    if not qml.rootObjects():
        print("Não foi possível carregar a tela do Jarbas.", file=sys.stderr)
        return 1

    app.aboutToQuit.connect(voice.shutdown)
    app.aboutToQuit.connect(automation_scheduler.stop)
    app.aboutToQuit.connect(observe.shutdown)
    # O agendador precisa do loop rodando: liga na primeira volta (recupera as perdidas).
    loop.call_soon(automation_scheduler.start)
    app.aboutToQuit.connect(speaker.shutdown)
    if wake is not None:
        app.aboutToQuit.connect(wake.stop)
        wake_task = asyncio.ensure_future(wake.start())  # noqa: F841 - mantém a tarefa viva
    app.aboutToQuit.connect(loop.stop)
    warm_task = asyncio.ensure_future(warm_up_local(engine))  # noqa: F841 - mantém a tarefa viva
    with loop:
        loop.run_forever()
    return 0
