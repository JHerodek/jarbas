"""Painel de widgets dentro da janela principal (specs/widgets/panel/spec.md).

Guarda quais widgets estão abertos e onde está cada cartão, em fração da área do
painel (0 a 1), para a posição sobreviver a mudanças de tamanho da janela. A posição
vai ao banco quando o usuário solta o cartão (`move`), não a cada pixel.
"""

import logging
from collections.abc import Iterable
from typing import Protocol

from PySide6.QtCore import QObject, Signal

from jarbas.widgets.base import Widget

log = logging.getLogger(__name__)

Position = tuple[float, float]


class PositionStore(Protocol):
    def get(self, widget_id: str) -> Position | None: ...

    def set(self, widget_id: str, x: float, y: float) -> None: ...


def fit_fraction(value: float, card: float, area: float) -> float:
    """Ajusta a posição (fração) para o cartão caber na área.

    Sem área conhecida (0), só limita a fração a 0..1. Se o cartão não cabe na área,
    fica na origem.
    """
    if area <= 0:
        return min(max(value, 0.0), 1.0)
    if area <= card:
        return 0.0
    return min(max(value, 0.0), 1.0 - card / area)


class WidgetPanel(QObject):
    changed = Signal()

    def __init__(
        self,
        widgets: Iterable[Widget],
        positions: PositionStore,
        area: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        super().__init__()
        self._widgets: dict[str, Widget] = {w.widget_id: w for w in widgets}
        self._positions = positions
        self._area = area
        self._known: dict[str, Position] = {}
        self._open: list[str] = []
        self.last_error = ""

    def available(self) -> list[str]:
        return list(self._widgets)

    def widget(self, widget_id: str) -> Widget:
        """O objeto do widget, para quem precisa da lógica dele (ex.: o pomodoro conta o tempo)."""
        return self._get(widget_id)

    def open_ids(self) -> list[str]:
        """Ids dos widgets abertos, do fundo para o topo."""
        return list(self._open)

    def is_open(self, widget_id: str) -> bool:
        return widget_id in self._open

    def set_area(self, width: float, height: float) -> None:
        """Informa o tamanho atual da área do painel. Posições são reajustadas na leitura."""
        self._area = (width, height)
        self.changed.emit()

    def position(self, widget_id: str) -> Position:
        """Posição do cartão, já ajustada para caber na área atual."""
        widget = self._get(widget_id)
        x, y = self._raw_position(widget_id)
        width, height = self._area
        return (
            fit_fraction(x, widget.width, width),
            fit_fraction(y, widget.height, height),
        )

    def open(self, widget_id: str) -> None:
        widget = self._get(widget_id)
        if widget_id in self._open:
            self._open.remove(widget_id)
            self._open.append(widget_id)
            self.changed.emit()
            return
        try:
            widget.open()
        except Exception:
            # Um widget com falha não derruba o painel: ele só não abre.
            log.exception("widget %s falhou ao abrir", widget_id)
            self.last_error = f"Não consegui abrir {widget.title}. Tente de novo."
            self.changed.emit()
            return
        self._open.append(widget_id)
        self.changed.emit()

    def close(self, widget_id: str) -> None:
        if widget_id not in self._open:
            return
        widget = self._get(widget_id)
        try:
            widget.close()
        except Exception:
            log.exception("widget %s falhou ao fechar", widget_id)
        self._open.remove(widget_id)
        self.changed.emit()

    def close_all(self) -> None:
        """Fecha todos os cartões. As posições salvas continuam no banco."""
        for widget_id in list(self._open):
            self.close(widget_id)

    def move(self, widget_id: str, x: float, y: float) -> None:
        """Grava a nova posição (fração da área) quando o usuário solta o cartão."""
        widget = self._get(widget_id)
        width, height = self._area
        fitted = (
            fit_fraction(x, widget.width, width),
            fit_fraction(y, widget.height, height),
        )
        self._known[widget_id] = fitted
        self._positions.set(widget_id, *fitted)
        self.changed.emit()

    def _raw_position(self, widget_id: str) -> Position:
        if widget_id not in self._known:
            saved = self._positions.get(widget_id)
            self._known[widget_id] = saved if saved is not None else (0.0, 0.0)
        return self._known[widget_id]

    def _get(self, widget_id: str) -> Widget:
        try:
            return self._widgets[widget_id]
        except KeyError:
            raise KeyError(f"widget desconhecido: {widget_id}") from None
