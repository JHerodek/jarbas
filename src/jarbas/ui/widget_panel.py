"""Ponte entre o `WidgetPanel` (Python) e a tela (QML).

A tela recebe um JSON com o estado do painel e chama os métodos de abrir, fechar, mover e
informar a área. Nenhuma regra nova aqui: é só tradução para o painel existente.
"""

import json
from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from jarbas.widgets.panel import WidgetPanel


class WidgetPanelBridge(QObject):
    changed = Signal()

    def __init__(self, panel: WidgetPanel) -> None:
        super().__init__()
        self._panel = panel
        panel.changed.connect(self.changed)

    def snapshot(self) -> dict[str, Any]:
        widgets: list[dict[str, Any]] = []
        for widget_id in self._panel.available():
            widget = self._panel.widget(widget_id)
            x, y = self._panel.position(widget_id)
            widgets.append(
                {
                    "id": widget_id,
                    "title": widget.title,
                    "open": self._panel.is_open(widget_id),
                    "x": x,
                    "y": y,
                    "width": widget.width,
                    "height": widget.height,
                }
            )
        return {"widgets": widgets, "error": self._panel.last_error}

    @Property(str, notify=changed)
    def stateJson(self) -> str:  # noqa: N802 - nome usado pela tela
        return json.dumps(self.snapshot())

    @Slot(str)
    def open(self, widget_id: str) -> None:
        self._panel.open(widget_id)

    @Slot(str)
    def close(self, widget_id: str) -> None:
        self._panel.close(widget_id)

    @Slot()
    def closeAll(self) -> None:  # noqa: N802 - nome usado pela tela
        self._panel.close_all()

    @Slot(str, float, float)
    def move(self, widget_id: str, x: float, y: float) -> None:
        self._panel.move(widget_id, x, y)

    @Slot(float, float)
    def setArea(self, width: float, height: float) -> None:  # noqa: N802 - nome usado pela tela
        self._panel.set_area(width, height)
