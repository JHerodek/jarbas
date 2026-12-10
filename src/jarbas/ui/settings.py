"""Controlador da tela de configurações: modelo e chave do Gemini, e o login do Claude.

A chave nunca é exposta como propriedade: a tela só sabe se há uma guardada.
"""

from collections.abc import Callable

from PySide6.QtCore import Property, QObject, Signal, Slot


class SettingsController(QObject):
    keySavedChanged = Signal()
    modelChanged = Signal()

    def __init__(
        self,
        gemini_model: str,
        key_saved: bool,
        claude_auth: str,
        on_save: Callable[[str, str], None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._model = gemini_model
        self._key_saved = key_saved
        self._claude_auth = claude_auth
        self._on_save = on_save

    @Property(str, notify=modelChanged)
    def geminiModel(self) -> str:
        return self._model

    @Property(bool, notify=keySavedChanged)
    def geminiKeySaved(self) -> bool:
        return self._key_saved

    @Property(str, constant=True)
    def claudeAuth(self) -> str:
        """Como o Claude se autentica: chave de API ou login do Claude Code."""
        return self._claude_auth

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
