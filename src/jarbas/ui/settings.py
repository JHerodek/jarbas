"""Controlador da tela de configurações: modelo e chave do Gemini, e o login do Claude.

A chave nunca é exposta como propriedade: a tela só sabe se há uma guardada.
"""

from collections.abc import Callable

from PySide6.QtCore import Property, QObject, Signal, Slot


class SettingsController(QObject):
    keySavedChanged = Signal()
    modelChanged = Signal()
    gemmaModelChanged = Signal()
    claudeLoginChanged = Signal()

    def __init__(
        self,
        gemini_model: str,
        key_saved: bool,
        claude_auth: str,
        on_save: Callable[[str, str], None],
        parent: QObject | None = None,
        gemma_model: str = "",
        on_save_gemma: Callable[[str], None] | None = None,
        on_claude_login: Callable[[], str] | None = None,
    ) -> None:
        super().__init__(parent)
        self._model = gemini_model
        self._key_saved = key_saved
        self._claude_auth = claude_auth
        self._on_save = on_save
        self._gemma_model = gemma_model
        self._on_save_gemma = on_save_gemma
        self._on_claude_login = on_claude_login
        self._claude_login_message = ""

    @Property(str, notify=modelChanged)
    def geminiModel(self) -> str:
        return self._model

    @Property(str, notify=gemmaModelChanged)
    def gemmaModel(self) -> str:
        """Apelido do modelo da IA local no Foundry Local (ex.: qwen3-4b). Não é segredo."""
        return self._gemma_model

    @Property(bool, notify=keySavedChanged)
    def geminiKeySaved(self) -> bool:
        return self._key_saved

    @Property(str, constant=True)
    def claudeAuth(self) -> str:
        """Como o Claude se autentica: chave de API ou login do Claude Code."""
        return self._claude_auth

    @Property(str, notify=claudeLoginChanged)
    def claudeLoginMessage(self) -> str:
        """Última resposta do botão de login do Claude (abriu, falhou, o que fazer)."""
        return self._claude_login_message

    @Slot()
    def openClaudeLogin(self) -> None:
        """Abre o login do Claude Code. A senha nunca passa pelo Jarbas."""
        if self._on_claude_login is None:
            return
        self._claude_login_message = self._on_claude_login()
        self.claudeLoginChanged.emit()

    @Slot(str, str)
    def save(self, model: str, key: str) -> None:
        """Grava o modelo e, se foi digitada, a chave. Campo vazio mantém o valor atual."""
        model = model.strip()
        key = key.strip()
        self._on_save(model, key)
        if model != self._model:
            self._model = model
            self.modelChanged.emit()
        if key and not self._key_saved:
            self._key_saved = True
            self.keySavedChanged.emit()

    @Slot(str)
    def saveGemma(self, model: str) -> None:
        """Grava o modelo da IA local. Campo vazio é recusado: o motor precisa de um modelo."""
        model = model.strip()
        if not model or self._on_save_gemma is None:
            return
        self._on_save_gemma(model)
        if model != self._gemma_model:
            self._gemma_model = model
            self.gemmaModelChanged.emit()
