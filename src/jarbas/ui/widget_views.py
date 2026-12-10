"""Pontes entre cada widget e a sua tela QML (F5-T11).

Cada widget tem uma ponte com o que a tela mostra e com as ações que ela chama. As regras
continuam nos widgets (`src/jarbas/widgets`); a ponte só traduz, faz o relógio andar e avisa
a tela quando algo muda. Tudo roda na thread da interface.
"""

from collections.abc import Callable

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from jarbas.widgets.base import Widget
from jarbas.widgets.calculator import CalculatorWidget
from jarbas.widgets.clock import ClockWidget
from jarbas.widgets.markdown_editor import CHANGED_ON_DISK, EditorError, MarkdownEditorWidget
from jarbas.widgets.panel import WidgetPanel
from jarbas.widgets.pomodoro import (
    FOCUS,
    LONG_BREAK,
    SHORT_BREAK,
    PomodoroError,
    PomodoroSettings,
    PomodoroWidget,
    parse_settings,
)
from jarbas.widgets.terminal import TerminalError, TerminalWidget

STEP_LABELS = {FOCUS: "Foco", SHORT_BREAK: "Pausa curta", LONG_BREAK: "Pausa longa"}
TERMINAL_LINES_SHOWN = 200


def _mm_ss(seconds: int) -> str:
    minutes, rest = divmod(seconds, 60)
    return f"{minutes:02d}:{rest:02d}"


class ClockView(QObject):
    changed = Signal()

    def __init__(self, panel: WidgetPanel, widget: ClockWidget) -> None:
        super().__init__()
        self._panel = panel
        self._widget = widget
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self.sync)
        self._timer.start()
        panel.changed.connect(self.sync)

    @Property(str, notify=changed)
    def timeText(self) -> str:  # noqa: N802 - nome usado pela tela
        return self._widget.time_text

    @Property(str, notify=changed)
    def dateText(self) -> str:  # noqa: N802 - nome usado pela tela
        return self._widget.date_text

    @Slot()
    def sync(self) -> None:
        if self._panel.is_open(self._widget.widget_id):
            self._widget.refresh()
        self.changed.emit()


class CalculatorView(QObject):
    changed = Signal()

    def __init__(self, panel: WidgetPanel, widget: CalculatorWidget) -> None:
        super().__init__()
        self._panel = panel
        self._widget = widget
        self._draft = ""
        panel.changed.connect(self.sync)

    @Property(str, notify=changed)
    def resultText(self) -> str:  # noqa: N802 - nome usado pela tela
        return self._widget.result_text

    @Property(str, notify=changed)
    def errorText(self) -> str:  # noqa: N802 - nome usado pela tela
        return self._widget.error_text

    @Property(str, notify=changed)
    def historyText(self) -> str:  # noqa: N802 - nome usado pela tela
        return "\n".join(f"{expression} = {value}" for expression, value in self._widget.history)

    @Property(str, notify=changed)
    def draft(self) -> str:
        """Texto digitado e ainda não enviado; fica disponível quando a tela é montada de novo."""
        return self._draft

    @Slot(str)
    def setDraft(self, text: str) -> None:  # noqa: N802 - nome usado pela tela
        self._draft = text

    @Slot(str)
    def submit(self, expression: str) -> None:
        self._widget.submit(expression)
        self.changed.emit()

    @Slot()
    def sync(self) -> None:
        self.changed.emit()


class PomodoroView(QObject):
    changed = Signal()

    def __init__(
        self,
        panel: WidgetPanel,
        widget: PomodoroWidget,
        save_settings: Callable[[PomodoroSettings], None] | None = None,
    ) -> None:
        super().__init__()
        self._panel = panel
        self._widget = widget
        self._save_settings = save_settings
        self._settings_error = ""
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self.sync)
        self._timer.start()
        panel.changed.connect(self.sync)

    @Property(str, notify=changed)
    def timeText(self) -> str:  # noqa: N802 - nome usado pela tela
        return _mm_ss(self._widget.remaining_seconds())

    @Property(str, notify=changed)
    def stepText(self) -> str:  # noqa: N802 - nome usado pela tela
        return STEP_LABELS[self._widget.current_kind]

    @Property(str, notify=changed)
    def cycleText(self) -> str:  # noqa: N802 - nome usado pela tela
        return f"Ciclos concluídos: {self._widget.cycle_count}"

    @Property(str, notify=changed)
    def message(self) -> str:
        return self._widget.message

    @Property(bool, notify=changed)
    def running(self) -> bool:
        return self._widget.running

    @Property(bool, notify=changed)
    def paused(self) -> bool:
        """Parado no meio de uma etapa: o botão Retomar aparece."""
        started = self._widget.remaining_seconds() < self._widget.duration_seconds()
        return not self._widget.running and started

    @Property(str, notify=changed)
    def focusText(self) -> str:  # noqa: N802 - nome usado pela tela
        return str(self._widget.settings.focus_minutes)

    @Property(str, notify=changed)
    def shortText(self) -> str:  # noqa: N802 - nome usado pela tela
        return str(self._widget.settings.short_break_minutes)

    @Property(str, notify=changed)
    def longText(self) -> str:  # noqa: N802 - nome usado pela tela
        return str(self._widget.settings.long_break_minutes)

    @Property(str, notify=changed)
    def countText(self) -> str:  # noqa: N802 - nome usado pela tela
        return str(self._widget.settings.focus_before_long_break)

    @Property(str, notify=changed)
    def settingsError(self) -> str:  # noqa: N802 - nome usado pela tela
        return self._settings_error

    @Slot(str, str, str, str)
    def saveSettings(  # noqa: N802 - nome usado pela tela
        self, focus: str, short: str, long: str, count: str
    ) -> None:
        """Valida os quatro campos, troca os tempos do widget e só então grava no config.toml."""
        try:
            settings = parse_settings(focus, short, long, count)
            # Primeiro o widget (recusa com o pomodoro rodando), depois o config.toml: assim a
            # configuração nunca fica com tempos que o widget recusou.
            previous = self._widget.settings
            self._widget.set_settings(settings)
            if self._save_settings is not None:
                try:
                    self._save_settings(settings)
                except OSError:
                    self._widget.set_settings(previous)
                    raise
            self._settings_error = ""
        except PomodoroError as error:
            self._settings_error = str(error)
        except OSError as error:
            self._settings_error = f"Não foi possível gravar a configuração: {error}"
        self.changed.emit()

    @Slot()
    def start(self) -> None:
        self._widget.start()
        self.changed.emit()

    @Slot()
    def pause(self) -> None:
        self._widget.pause()
        self.changed.emit()

    @Slot()
    def resume(self) -> None:
        self._widget.resume()
        self.changed.emit()

    @Slot()
    def reset(self) -> None:
        self._widget.reset()
        self.changed.emit()

    @Slot()
    def sync(self) -> None:
        if self._panel.is_open(self._widget.widget_id):
            self._widget.tick()
        self.changed.emit()


class MarkdownView(QObject):
    changed = Signal()

    def __init__(self, panel: WidgetPanel, widget: MarkdownEditorWidget) -> None:
        super().__init__()
        self._panel = panel
        self._widget = widget
        self._error = ""
        panel.changed.connect(self.sync)

    @Property(str, notify=changed)
    def text(self) -> str:
        """Texto do arquivo aberto. A tela lê ao abrir ou depois de Abrir, não a cada tecla."""
        return self._widget.text

    @Property(str, notify=changed)
    def preview(self) -> str:
        return self._widget.preview

    @Property(str, notify=changed)
    def errorText(self) -> str:  # noqa: N802 - nome usado pela tela
        return self._error

    @Property(bool, notify=changed)
    def needsConfirm(self) -> bool:  # noqa: N802 - nome usado pela tela
        return self._error == CHANGED_ON_DISK

    @Slot(str)
    def openFile(self, path: str) -> None:  # noqa: N802 - nome usado pela tela
        self._run(lambda: self._widget.open_file(path))

    @Slot(str)
    def edit(self, text: str) -> None:
        self._widget.edit(text)
        self.changed.emit()

    @Slot(bool)
    def save(self, confirm: bool) -> None:
        self._run(lambda: self._widget.save(confirm_overwrite=confirm))

    @Slot()
    def sync(self) -> None:
        self.changed.emit()

    def _run(self, action: Callable[[], None]) -> None:
        try:
            action()
            self._error = ""
        except EditorError as error:
            self._error = str(error)
        self.changed.emit()


class TerminalView(QObject):
    changed = Signal()

    def __init__(self, panel: WidgetPanel, widget: TerminalWidget) -> None:
        super().__init__()
        self._panel = panel
        self._widget = widget
        self._error = ""
        self._shown = ""
        # A saída chega de outra thread; a tela só é avisada aqui, na thread da interface.
        self._timer = QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self._poll)
        self._timer.start()
        panel.changed.connect(self.sync)

    @Property(str, notify=changed)
    def output(self) -> str:
        return self._current_output()

    @Property(str, notify=changed)
    def errorText(self) -> str:  # noqa: N802 - nome usado pela tela
        return self._error

    @Slot(str)
    def send(self, text: str) -> None:
        try:
            self._widget.send(text)
            self._error = ""
        except TerminalError as error:
            self._error = str(error)
        self.changed.emit()

    @Slot()
    def sync(self) -> None:
        self.changed.emit()

    def _current_output(self) -> str:
        return "\n".join(self._widget.lines[-TERMINAL_LINES_SHOWN:])

    def _poll(self) -> None:
        text = self._current_output()
        if text != self._shown:
            self._shown = text
            self.changed.emit()


def build_widget_view(
    panel: WidgetPanel,
    widget: Widget,
    save_pomodoro_settings: Callable[[PomodoroSettings], None] | None = None,
) -> QObject | None:
    """Ponte da tela do widget. Widget sem tela própria devolve None."""
    if isinstance(widget, ClockWidget):
        return ClockView(panel, widget)
    if isinstance(widget, CalculatorWidget):
        return CalculatorView(panel, widget)
    if isinstance(widget, PomodoroWidget):
        return PomodoroView(panel, widget, save_pomodoro_settings)
    if isinstance(widget, MarkdownEditorWidget):
        return MarkdownView(panel, widget)
    if isinstance(widget, TerminalWidget):
        return TerminalView(panel, widget)
    return None


class WidgetViewsBridge(QObject):
    """Entrega à tela a ponte de cada widget, pelo id. Exposta como `widgetViews`."""

    def __init__(
        self,
        panel: WidgetPanel,
        save_pomodoro_settings: Callable[[PomodoroSettings], None] | None = None,
    ) -> None:
        super().__init__()
        self._views: dict[str, QObject] = {}
        for widget_id in panel.available():
            view = build_widget_view(panel, panel.widget(widget_id), save_pomodoro_settings)
            if view is not None:
                self._views[widget_id] = view

    @Slot(str, result=QObject)
    def viewFor(self, widget_id: str) -> QObject | None:  # noqa: N802 - nome usado pela tela
        return self._views.get(widget_id)
