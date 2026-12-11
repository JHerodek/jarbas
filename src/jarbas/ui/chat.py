"""Controlador do chat: liga a tela (QML) ao motor, sem bloquear a interface.

O envio roda como tarefa asyncio no loop integrado ao Qt (qasync). A tela recebe
as mensagens pela propriedade `messages` e atualiza a cada pedaço de texto.
"""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication

from jarbas.config import ENGINES
from jarbas.engines.base import Done, Engine, EngineError, EngineQuotaExceeded, Message, TextDelta
from jarbas.engines.local import LocalEngine
from jarbas.engines.router import EngineRouter
from jarbas.storage.chat_repository import ChatRepository
from jarbas.voice.commands import Reply, ToEngine, VoiceRouter
from jarbas.voice.stt import TranscriptionError, WhisperTranscriber
from jarbas.voice.tts import Speaker, SpeechError

QUOTA_MESSAGE = "Os motores estão sem cota no momento. Tente de novo mais tarde."
SWITCH_NOTICE = (
    "O Claude está sem cota ou indisponível: esta resposta veio do Gemini (motor reserva)."
)


# A IA local só responde quando Claude e Gemini não podem.
# O aviso diz que ele tende a ser pior e mais lento.
def gemma_switch_notice(model: str = "") -> str:
    """Aviso de troca para a IA local; com o modelo, mostra "IA local · <modelo>" (F9-T04)."""
    where = f"IA local · {model}" if model else "IA local"
    return (
        f"Claude e Gemini estão indisponíveis: esta resposta veio da {where}. "
        "Ele tende a responder pior e mais devagar."
    )


GEMMA_SWITCH_NOTICE = gemma_switch_notice()
# Ordem das opções no seletor de motor.
ENGINE_MODE_ORDER = ("auto", "claude", "gemini", "gemma")
ENGINE_LABELS = {"claude": "Claude", "gemini": "Gemini", "gemma": "IA local"}
AUTO_HINT_WITH_CLAUDE = "Claude primeiro; Gemini e IA local se ele falhar"
AUTO_HINT_WITHOUT_CLAUDE = "Gemini primeiro; IA local se ele falhar"
VOICE_UNAVAILABLE = "A voz não está pronta. Baixe o modelo de transcrição e tente de novo."
STOPPED_NOTICE = "Resposta interrompida."
STOPPED_EMPTY = "(resposta interrompida antes do primeiro trecho)"
BUSY_NOTICE = "Espere a resposta atual terminar ou clique em Parar."
TITLE_LENGTH = 60


@dataclass
class VoiceServices:
    """O que a conversa por voz usa: transcrição, tabela de comandos e fala."""

    transcriber: WhisperTranscriber
    router: VoiceRouter
    speaker: Speaker


class ChatController(QObject):
    messagesChanged = Signal()
    busyChanged = Signal()
    faceStateChanged = Signal()
    engineChanged = Signal()
    noticeChanged = Signal()
    confirmChanged = Signal()
    amplitudeChanged = Signal()
    visemeChanged = Signal()
    voicePromptChanged = Signal()
    conversationsChanged = Signal()
    conversationChanged = Signal()
    # A amplitude da fala chega da thread de fala; este sinal a leva para a thread da interface.
    _amplitudeArrived = Signal(float)
    # O formato de boca de cada fonema chega da mesma thread de fala.
    _visemeArrived = Signal(str)

    def __init__(
        self,
        engine: Engine,
        repository: ChatRepository | None = None,
        parent: QObject | None = None,
        low_power: bool = False,
        on_mode_changed: Callable[[str], None] | None = None,
        voice: VoiceServices | None = None,
        observe: Callable[[str], Awaitable[str | None]] | None = None,
        on_request_start: Callable[[], None] | None = None,
        on_claude_enabled_changed: Callable[[bool], None] | None = None,
    ) -> None:
        super().__init__(parent)
        # Chamado no início de cada pedido do usuário (texto ou voz): libera a parada de emergência.
        self._on_request_start = on_request_start
        self._low_power = low_power
        # Comandos da observação (texto e voz) são respondidos aqui, sem motor.
        self._observe = observe
        self._voice = voice
        self._voice_active = False
        self.last_voice_task: asyncio.Task[None] | None = None
        self._voice_prompt = ""
        self._amplitude = 0.0
        self._amplitudeArrived.connect(self._set_amplitude)
        if voice is not None:
            voice.speaker.bind_amplitude(self._amplitudeArrived.emit)
            voice.speaker.bind_viseme(self._visemeArrived.emit)
        self._viseme = ""
        self._visemeArrived.connect(self._set_viseme)
        self._face_state = "idle"
        self._engine = engine
        self._repository = repository
        self._on_mode_changed = on_mode_changed
        self._on_claude_enabled_changed = on_claude_enabled_changed
        self._conversation_id: int | None = None
        self._messages: list[dict[str, Any]] = []
        self._busy = False
        self._engine_label = ""
        self._notice = ""
        self._confirm_text = ""
        self._confirm_future: asyncio.Future[bool] | None = None
        self.last_task: asyncio.Task[None] | None = None
        self._conversations: list[dict[str, Any]] = []
        self._refresh_engine_label()
        self._reload_conversations()

    # --- Conversas (barra lateral) -------------------------------------------------------

    @Property(list, notify=conversationsChanged)
    def conversations(self) -> list[dict[str, Any]]:
        """Conversas guardadas, as mais recentes primeiro: `id`, `title` e `updated`."""
        return list(self._conversations)

    @Property(int, notify=conversationChanged)
    def conversationId(self) -> int:
        """Conversa aberta (0 = nova conversa, ainda sem mensagens)."""
        return self._conversation_id or 0

    @Property(str, notify=conversationChanged)
    def conversationTitle(self) -> str:
        """Título da conversa aberta; vazio na conversa nova."""
        for item in self._conversations:
            if item["id"] == self._conversation_id:
                return str(item["title"])
        return ""

    @Slot()
    def newConversation(self) -> None:
        """Começa uma conversa vazia. A anterior continua guardada no histórico."""
        if self._busy:
            self._set_notice(BUSY_NOTICE)
            return
        self._conversation_id = None
        self._messages = []
        self._set_notice("")
        self.messagesChanged.emit()
        self.conversationChanged.emit()

    @Slot(int)
    def openConversation(self, conversation_id: int) -> None:
        """Carrega uma conversa guardada; as próximas mensagens continuam nela."""
        if self._repository is None or conversation_id == self._conversation_id:
            return
        if self._busy:
            self._set_notice(BUSY_NOTICE)
            return
        rows = self._repository.messages(conversation_id)
        self._conversation_id = conversation_id
        self._messages = [{"role": role, "content": content} for role, content in rows]
        self._set_notice("")
        self.messagesChanged.emit()
        self.conversationChanged.emit()

    @Slot(int)
    def deleteConversation(self, conversation_id: int) -> None:
        """Apaga uma conversa guardada. Apagar a aberta volta para uma conversa nova."""
        if self._repository is None:
            return
        if conversation_id == self._conversation_id:
            if self._busy:
                self._set_notice(BUSY_NOTICE)
                return
            self._conversation_id = None
            self._messages = []
            self.messagesChanged.emit()
        self._repository.delete_conversation(conversation_id)
        self._reload_conversations()
        self.conversationChanged.emit()

    def _reload_conversations(self) -> None:
        if self._repository is None:
            return
        self._conversations = [
            {"id": c.id, "title": c.title, "updated": c.updated_at}
            for c in self._repository.conversations()
        ]
        self.conversationsChanged.emit()

    # --- Ações da tela --------------------------------------------------------------------

    @Slot()
    def stop(self) -> None:
        """Interrompe a resposta em andamento; o trecho já recebido fica no histórico."""
        task = self.last_task
        if self._busy and task is not None and not task.done():
            task.cancel()

    @Slot(str)
    def copyText(self, text: str) -> None:
        """Copia o texto de uma mensagem para a área de transferência."""
        clipboard = QGuiApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(text)

    @Slot()
    def dismissNotice(self) -> None:
        """Fecha o aviso mostrado acima da caixa de mensagem."""
        self._set_notice("")

    @Property(list, notify=messagesChanged)
    def messages(self) -> list[dict[str, Any]]:
        return list(self._messages)

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._busy

    @Property(str, notify=faceStateChanged)
    def faceState(self) -> str:
        """Estado do rosto: `listening` com o microfone gravando, `thinking` ao enviar,
        `speaking` na resposta, `idle` ao fim."""
        return self._face_state

    @Slot(bool)
    def setListening(self, listening: bool) -> None:
        """Microfone gravando (botão Falar ou palavra "Jarbas"): o rosto mostra que escuta.

        Só sai de `idle` e só volta de `listening`: não interrompe uma resposta em curso.
        """
        if listening and self._face_state == "idle":
            self._set_face_state("listening")
        elif not listening and self._face_state == "listening":
            self._set_face_state("idle")
            self._set_amplitude(0.0)

    @Slot(float)
    def setMicLevel(self, level: float) -> None:
        """Volume do microfone (0 a 1) enquanto escuta, para o rosto reagir à voz do usuário."""
        if self._face_state == "listening":
            self._set_amplitude(min(1.0, max(0.0, level)))

    @Property(bool, constant=True)
    def lowPower(self) -> bool:
        """Modo leve do rosto, vindo da configuração."""
        return self._low_power

    @Property(str, notify=engineChanged)
    def engineLabel(self) -> str:
        """Motor que respondeu por último (ou o principal, antes da primeira resposta)."""
        return self._engine_label

    @Property(str, notify=noticeChanged)
    def notice(self) -> str:
        """Aviso da última resposta, por exemplo quando houve troca de motor."""
        return self._notice

    @Property(float, notify=amplitudeChanged)
    def amplitude(self) -> float:
        """Volume (0 a 1) para o rosto: a fala do Jarbas, ou o microfone enquanto escuta."""
        return self._amplitude

    @Property(str, notify=visemeChanged)
    def viseme(self) -> str:
        """Formato de boca do fonema que o Jarbas está falando (voice/visemes.py); vazio quando
        a voz não informa os fonemas ou fora da fala."""
        return self._viseme

    @Slot(object)
    def handleVoiceAudio(self, audio: object) -> None:
        """Áudio pronto do botão Falar: agenda a conversa por voz e retorna na hora."""
        if isinstance(audio, bytes) and audio and self._voice is not None:
            self.last_voice_task = asyncio.ensure_future(self.voice_turn(audio))

    @property
    def voice_active(self) -> bool:
        """True enquanto um pedido de voz está em andamento (o registro bloqueia o terminal)."""
        return self._voice_active

    async def voice_turn(self, audio: bytes) -> None:
        """Áudio → texto → tabela de comandos ou motor → fala. Uma conversa por vez."""
        voice = self._voice
        if voice is None or self._busy or self._voice_active:
            return
        self._voice_active = True
        self._set_face_state("thinking")
        try:
            try:
                text = await voice.transcriber.transcribe(audio)
            except TranscriptionError as exc:
                self._set_notice(str(exc))
                await self._speak(VOICE_UNAVAILABLE)
                return
            self._begin_request()

            routed = await voice.router.route(text)
            if isinstance(routed, ToEngine):
                # Observação e motor, sem passar de novo pela tabela (F9-T03).
                if not await self._answer_by_observe(routed.text):
                    await self._ask_engine(routed.text)
                await self._speak(str(self._messages[-1]["content"]))
                return

            await self._deliver_reply(routed, user_text=text)
        finally:
            self._refresh_voice_prompt()
            self._voice_active = False
            self._set_face_state("idle")

    @Property(str, notify=voicePromptChanged)
    def voicePrompt(self) -> str:
        """Confirmação pedida por voz (gravar arquivo, rodar script); vazia quando não há."""
        return self._voice_prompt

    @Slot()
    def confirmVoice(self) -> None:
        """Botão Sim da tela: confirma a ação pendente pedida por voz."""
        self.last_voice_task = asyncio.ensure_future(self._answer_voice_prompt(True))

    @Slot()
    def cancelVoice(self) -> None:
        """Botão Não da tela: cancela a ação pendente pedida por voz."""
        self.last_voice_task = asyncio.ensure_future(self._answer_voice_prompt(False))

    async def _answer_voice_prompt(self, allowed: bool) -> None:
        voice = self._voice
        if voice is None or self._voice_active:
            return
        self._voice_active = True
        try:
            reply = await voice.router.confirm() if allowed else voice.router.cancel()
            await self._deliver_reply(reply, user_text="")
        finally:
            self._refresh_voice_prompt()
            self._voice_active = False
            self._set_face_state("idle")

    async def _deliver_reply(self, reply: Reply, user_text: str, *, speak: bool = True) -> None:
        """Mostra no chat e, se `speak`, fala a resposta da tabela de comandos (sem motor)."""
        if not reply.spoken and not reply.shown:
            return  # ex.: "sim" sem nenhuma ação pendente
        if user_text:
            self._append("user", user_text)
            self._save("user", user_text)
        shown = reply.shown or reply.spoken
        self._append("assistant", shown)
        self._save("assistant", shown)
        if speak:
            await self._speak(reply.spoken)

    def _refresh_voice_prompt(self) -> None:
        prompt = self._voice.router.pending_prompt if self._voice is not None else ""
        if prompt != self._voice_prompt:
            self._voice_prompt = prompt
            self.voicePromptChanged.emit()

    async def _speak(self, text: str) -> None:
        """Fala o texto com o rosto em `speaking`; a amplitude chega pelo sinal."""
        if not text or self._voice is None:
            return
        self._set_face_state("speaking")
        try:
            await self._voice.speaker.say(text)
        except SpeechError as exc:
            self._set_notice(str(exc))
        finally:
            self._set_viseme("")

    @Property(str, notify=confirmChanged)
    def pendingConfirm(self) -> str:
        """Pedido de confirmação em aberto (vazio quando não há nenhum)."""
        return self._confirm_text

    async def request_confirmation(self, tool_name: str, tool_input: dict[str, Any]) -> bool:
        """Pergunta na tela se o usuário autoriza uma ação. Sem resposta, vale 'não'."""
        if self._confirm_future is not None:
            return False  # só um pedido por vez
        loop = asyncio.get_running_loop()
        self._confirm_future = loop.create_future()
        detail = str(
            tool_input.get("detalhe")
            or tool_input.get("command")
            or tool_input.get("file_path")
            or ""
        )
        self._confirm_text = f"O Jarbas quer usar {tool_name}: {detail[:200]}"
        self.confirmChanged.emit()
        try:
            return await self._confirm_future
        finally:
            self._confirm_future = None
            self._confirm_text = ""
            self.confirmChanged.emit()

    @Slot(bool)
    def answerConfirmation(self, allowed: bool) -> None:
        """Resposta do usuário ao diálogo de confirmação."""
        if self._confirm_future is not None and not self._confirm_future.done():
            self._confirm_future.set_result(allowed)

    @Property(str, notify=engineChanged)
    def engineMode(self) -> str:
        """Modo escolhido: `auto`, `claude` ou `gemini`."""
        return self._engine.mode if isinstance(self._engine, EngineRouter) else ""

    @Property(list, notify=engineChanged)
    def engineModes(self) -> list[str]:
        """Opções do seletor de motor; sem `claude` enquanto ele está desligado."""
        return [mode for mode in ENGINE_MODE_ORDER if mode != "claude" or self.claudeEnabled]

    @Property(str, notify=engineChanged)
    def autoHint(self) -> str:
        """Dica do modo automático, conforme o interruptor do Claude (F9-T05)."""
        return AUTO_HINT_WITH_CLAUDE if self.claudeEnabled else AUTO_HINT_WITHOUT_CLAUDE

    @Property(bool, notify=engineChanged)
    def claudeEnabled(self) -> bool:
        """Se o roteador pode chamar o Claude (interruptor das Configurações)."""
        return not isinstance(self._engine, EngineRouter) or self._engine.claude_enabled

    @Slot(bool)
    def setClaudeEnabled(self, enabled: bool) -> None:
        """Liga ou desliga o Claude; desligado, o modo `claude` passa para `auto`."""
        if not isinstance(self._engine, EngineRouter) or self._engine.claude_enabled == enabled:
            return
        self._engine.claude_enabled = enabled
        if not enabled and self._engine.last_engine == self._engine.primary.name:
            self._engine.last_engine = None  # o indicador não fica mostrando um motor desligado
        if self._on_claude_enabled_changed is not None:
            self._on_claude_enabled_changed(enabled)
        if not enabled and self._engine.mode == "claude":
            self.setEngineMode("auto")
        self._refresh_engine_label()
        self.engineChanged.emit()

    @Slot(str)
    def setEngineMode(self, mode: str) -> None:
        """Muda o modo do roteador e avisa quem grava a configuração."""
        if mode not in ENGINES or not isinstance(self._engine, EngineRouter):
            return
        if mode == "claude" and not self._engine.claude_enabled:
            return
        self._engine.mode = mode  # validado em ENGINES acima
        if self._on_mode_changed is not None:
            self._on_mode_changed(mode)
        self._refresh_engine_label()
        self.engineChanged.emit()

    @Slot(str)
    def send(self, text: str) -> None:
        """Ponto de entrada da tela: agenda o envio e retorna na hora."""
        self.last_task = asyncio.ensure_future(self.submit(text))

    def _begin_request(self) -> None:
        if self._on_request_start is not None:
            self._on_request_start()

    async def submit(self, text: str) -> None:
        text = text.strip()
        if not text or self._busy:
            return
        self._begin_request()

        if await self._answer_by_observe(text):
            return
        if self._voice is not None:
            # Comandos fixos também no texto digitado (F9-T03): a mesma tabela da voz.
            routed = await self._voice.router.route(text)
            if not isinstance(routed, ToEngine):
                await self._deliver_reply(routed, user_text=text, speak=False)
                self._refresh_voice_prompt()
                return
            text = routed.text
        await self._ask_engine(text)

    async def _answer_by_observe(self, text: str) -> bool:
        """Resposta do mapeamento de ações, se ele tiver uma; True quando respondeu."""
        if self._observe is None:
            return False
        self._set_busy(True)
        try:
            answer = await self._observe(text)
        finally:
            self._set_busy(False)
        if answer is None:
            return False
        self._append("user", text)
        self._save("user", text)
        self._append("assistant", answer)
        self._save("assistant", answer)
        return True

    async def _ask_engine(self, text: str) -> None:
        """Manda o pedido ao motor ativo e mostra a resposta em streaming."""
        history = [Message(role=m["role"], content=m["content"]) for m in self._messages]
        history.append(Message(role="user", content=text))
        self._append("user", text)
        self._save("user", text)
        self._append("assistant", "")
        self._set_busy(True)
        self._set_notice("")
        self._set_face_state("thinking")
        try:
            async for event in self._engine.reply(history, []):
                if isinstance(event, TextDelta):
                    if not self._voice_active:  # em conversa por voz, a fala começa depois
                        self._set_face_state("speaking")
                    self._append_to_last_assistant(event.text)
                elif isinstance(event, Done):
                    break
        except EngineQuotaExceeded:
            self._replace_last_assistant(QUOTA_MESSAGE)
        except EngineError as exc:
            self._replace_last_assistant(f"Não consegui responder agora: {exc}")
        except asyncio.CancelledError:
            if not self._messages[-1]["content"]:
                self._replace_last_assistant(STOPPED_EMPTY)
            self._set_notice(STOPPED_NOTICE)
            raise
        finally:
            if not self._voice_active:
                self._set_face_state("idle")
            self._set_busy(False)
            self._refresh_engine_label()
            if self._switched_to_fallback() and self._notice != STOPPED_NOTICE:
                self._set_notice(self._switch_notice())
            reply = str(self._messages[-1]["content"])
            if reply:
                self._save("assistant", reply)

    def _switch_notice(self) -> str:
        if isinstance(self._engine, EngineRouter) and self._engine.last_engine == "gemma":
            return gemma_switch_notice(self._local_model())
        return SWITCH_NOTICE

    def _local_model(self) -> str:
        """Modelo da IA local em uso ("" se o motor local não é o Foundry Local)."""
        engine = self._engine.local if isinstance(self._engine, EngineRouter) else self._engine
        return engine.model if isinstance(engine, LocalEngine) else ""

    def _switched_to_fallback(self) -> bool:
        if not isinstance(self._engine, EngineRouter) or self._engine.mode != "auto":
            return False
        first = self._engine.first_choice()
        return (
            self._engine.last_engine is not None
            and first is not None
            and self._engine.last_engine != first.name
        )

    def _refresh_engine_label(self) -> None:
        if isinstance(self._engine, EngineRouter):
            first = self._engine.first_choice() or self._engine.primary
            name = self._engine.last_engine or first.name
        else:
            name = self._engine.name
        shown = ENGINE_LABELS.get(name, name)
        model = self._local_model()
        if name == "gemma" and model:
            shown = f"IA local · {model}"
        label = f"Motor: {shown}"
        if label != self._engine_label:
            self._engine_label = label
            self.engineChanged.emit()

    def _set_notice(self, value: str) -> None:
        if self._notice != value:
            self._notice = value
            self.noticeChanged.emit()

    def _save(self, role: str, content: str) -> None:
        """Grava a mensagem no histórico; a conversa é criada na primeira mensagem."""
        if self._repository is None:
            return
        created = self._conversation_id is None
        if self._conversation_id is None:
            title = " ".join(content.split())[:TITLE_LENGTH] or "Conversa"
            self._conversation_id = self._repository.create_conversation(title)
        self._repository.add_message(self._conversation_id, role, content)
        self._reload_conversations()  # a conversa sobe para o topo da lista
        if created:
            self.conversationChanged.emit()

    def _append(self, role: str, content: str) -> None:
        self._messages.append({"role": role, "content": content})
        self.messagesChanged.emit()

    def _append_to_last_assistant(self, text: str) -> None:
        self._messages[-1]["content"] += text
        self.messagesChanged.emit()

    def _replace_last_assistant(self, text: str) -> None:
        self._messages[-1]["content"] = text
        self.messagesChanged.emit()

    def _set_face_state(self, value: str) -> None:
        if self._face_state != value:
            self._face_state = value
            self.faceStateChanged.emit()

    def _set_amplitude(self, value: float) -> None:
        if self._amplitude != value:
            self._amplitude = value
            self.amplitudeChanged.emit()

    def _set_viseme(self, value: str) -> None:
        if self._viseme != value:
            self._viseme = value
            self.visemeChanged.emit()

    def _set_busy(self, value: bool) -> None:
        if self._busy != value:
            self._busy = value
            self.busyChanged.emit()
