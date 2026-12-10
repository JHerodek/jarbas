"""Item Qt que desenha o rosto com QPainter (equivalente ao `canvas` 2D).

O desenho é feito em poucos lotes por quadro, sem um objeto Qt por nó: as conexões são
agrupadas por nível de brilho e desenhadas com `drawLines`; os nós usam um sprite
(núcleo + halo) pré-renderizado. O item recebe estado e amplitude e avança a animação com
`advance(dt)`, chamado pela tela a cada quadro. Não conhece motores nem voz.

Por que não QSGGeometry: os nós de cena criados em Python são apagados pelo Qt de forma
imprevisível no PySide6 (o rosto sumia e a execução terminava em falha de segmentação).
"""

import logging
from collections import defaultdict

from PySide6.QtCore import Property, QLineF, QPointF, QRectF, Qt, Signal, Slot
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtQml import QmlElement
from PySide6.QtQuick import QQuickPaintedItem

from jarbas.ui.face.animation import (
    clamp_amplitude,
    idle_pulse,
    is_valid_state,
    mouth_offset,
    ramp_towards,
    thinking_wave,
)
from jarbas.ui.face.graph import FACE_ASPECT, FACE_WIDTH, FaceGraph, build_face_graph

log = logging.getLogger(__name__)

QML_IMPORT_NAME = "Jarbas.Face"
QML_IMPORT_MAJOR_VERSION = 1
QML_IMPORT_MINOR_VERSION = 0

GLOW_RGB = (0, 243, 255)
NODE_RADIUS = 2.0  # em unidades da tela do rosto (FACE_WIDTH de largura)
NODE_GLOW_RADIUS = 6.0
EDGE_WIDTH = 1.0
EDGE_GLOW_WIDTH = 3.0

# Brilho base (0 a 1), antes do pulso e da onda.
NODE_BASE = 1.0
EDGE_BASE = 0.6
EDGE_GLOW_BASE = 0.12
HALO_BASE = 0.3  # halo suave do sprite do nó

BRIGHTNESS_LEVELS = 12  # as conexões são agrupadas nestes níveis, um drawLines por nível


def _fit_face(width: float, height: float) -> tuple[float, float, float, float]:
    """Maior retângulo com a proporção do rosto, centralizado: (x, y, largura, altura)."""
    face_w = min(width, height * FACE_ASPECT)
    face_h = face_w / FACE_ASPECT
    return ((width - face_w) / 2, (height - face_h) / 2, face_w, face_h)


def _make_sprite(scale: float) -> QPixmap:
    """Sprite de um nó: halo translúcido com núcleo brilhante, no tamanho da tela atual."""
    halo = NODE_GLOW_RADIUS * scale
    core = NODE_RADIUS * scale
    size = int(halo * 2) + 3
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    centre = QPointF(size / 2, size / 2)
    gradient = QRadialGradient(centre, halo)
    gradient.setColorAt(0.0, QColor(*GLOW_RGB, round(255 * HALO_BASE * 2)))
    gradient.setColorAt(1.0, QColor(*GLOW_RGB, 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    painter.drawEllipse(centre, halo, halo)
    painter.setBrush(QColor(*GLOW_RGB, 255))
    painter.drawEllipse(centre, core, core)
    painter.end()
    return pixmap


@QmlElement
class NeuralFaceItem(QQuickPaintedItem):
    lowPowerChanged = Signal()
    nodeCountChanged = Signal()
    faceStateChanged = Signal()
    amplitudeChanged = Signal()

    def __init__(self, parent: QQuickPaintedItem | None = None) -> None:
        super().__init__(parent)
        self._low_power = False
        self._graph: FaceGraph = build_face_graph(low_power=False)
        self._face_state = "idle"
        self._amplitude = 0.0
        self._time = 0.0
        self._thinking_weight = 0.0
        self._speaking_weight = 0.0
        self._sprite: QPixmap | None = None
        self._sprite_scale = 0.0
        self.setAntialiasing(True)

    # --- propriedades ----------------------------------------------------

    def _get_low_power(self) -> bool:
        return self._low_power

    def _set_low_power(self, value: bool) -> None:
        if value == self._low_power:
            return
        self._low_power = value
        self._graph = build_face_graph(low_power=value)
        self.lowPowerChanged.emit()
        self.nodeCountChanged.emit()
        self.update()

    lowPower = Property(bool, _get_low_power, _set_low_power, notify=lowPowerChanged)

    def _get_node_count(self) -> int:
        return self._graph.node_count

    nodeCount = Property(int, _get_node_count, notify=nodeCountChanged)

    def _get_edge_count(self) -> int:
        return len(self._graph.edges)

    edgeCount = Property(int, _get_edge_count)

    def _get_face_state(self) -> str:
        return self._face_state

    def _set_face_state(self, value: str) -> None:
        if value == self._face_state:
            return
        if not is_valid_state(value):
            log.warning("estado do rosto inválido ignorado: %r", value)
            return
        self._face_state = value
        self.faceStateChanged.emit()
        self.update()

    faceState = Property(str, _get_face_state, _set_face_state, notify=faceStateChanged)

    def _get_amplitude(self) -> float:
        return self._amplitude

    def _set_amplitude(self, value: float) -> None:
        clamped = clamp_amplitude(value)
        if clamped == self._amplitude:
            return
        self._amplitude = clamped
        self.amplitudeChanged.emit()
        self.update()

    amplitude = Property(float, _get_amplitude, _set_amplitude, notify=amplitudeChanged)

    # --- animação ---------------------------------------------------------

    @Slot(float)
    def advance(self, dt: float) -> None:
        """Avança o relógio do rosto em `dt` segundos e redesenha."""
        dt = max(0.0, min(dt, 0.1))
        self._time += dt
        self._thinking_weight = ramp_towards(
            self._thinking_weight, 1.0 if self._face_state == "thinking" else 0.0, dt
        )
        self._speaking_weight = ramp_towards(
            self._speaking_weight, 1.0 if self._face_state == "speaking" else 0.0, dt
        )
        self.update()

    def mouth_positions(self) -> list[tuple[float, float]]:
        """Posições normalizadas (0 a 1) dos nós da boca no quadro atual."""
        amp = self._amplitude * self._speaking_weight
        return [(n.x, n.y + mouth_offset(n, amp)) for n in self._graph.nodes if n.group == "mouth"]

    # --- desenho ----------------------------------------------------------

    def _positions(self) -> list[tuple[float, float]]:
        amp = self._amplitude * self._speaking_weight
        return [(n.x, n.y + mouth_offset(n, amp)) for n in self._graph.nodes]

    def _pulse(self) -> float:
        """Pulso do estado ocioso; some aos poucos quando outro estado assume."""
        return idle_pulse(self._time) * (1.0 - max(self._thinking_weight, self._speaking_weight))

    def _wave_gain(self, x: float, base: float) -> float:
        """Brilho de um ponto em x (0 a 1) com pulso e onda de pensamento, limitado a 0..1."""
        wave = thinking_wave(x, self._time) * self._thinking_weight
        return min(1.0, base * (0.6 + 0.4 * self._pulse()) + 0.4 * wave)

    def _sprite_for(self, scale: float) -> QPixmap:
        if self._sprite is None or abs(scale - self._sprite_scale) > 1e-6:
            self._sprite = _make_sprite(scale)
            self._sprite_scale = scale
        return self._sprite

    def paint(self, painter: QPainter) -> None:
        width, height = self.width(), self.height()
        if width <= 0 or height <= 0:
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        ox, oy, fw, fh = _fit_face(width, height)
        scale = fw / FACE_WIDTH
        points = [QPointF(ox + x * fw, oy + y * fh) for x, y in self._positions()]

        self._paint_edges(painter, points, scale)
        self._paint_nodes(painter, points, scale)

    def _paint_edges(self, painter: QPainter, points: list[QPointF], scale: float) -> None:
        glow: dict[int, list[QLineF]] = defaultdict(list)
        lines: dict[int, list[QLineF]] = defaultdict(list)
        for a, b in self._graph.edges:
            mid_x = (self._graph.nodes[a].x + self._graph.nodes[b].x) / 2
            segment = QLineF(points[a], points[b])
            level = round(self._wave_gain(mid_x, EDGE_BASE) * BRIGHTNESS_LEVELS)
            lines[level].append(segment)
            glow_level = round(self._wave_gain(mid_x, EDGE_GLOW_BASE) * BRIGHTNESS_LEVELS)
            glow[glow_level].append(segment)
        for layer, width in ((glow, EDGE_GLOW_WIDTH), (lines, EDGE_WIDTH)):
            for level, segments in layer.items():
                alpha = round(255 * level / BRIGHTNESS_LEVELS)
                if alpha == 0:
                    continue
                pen = QPen(QColor(*GLOW_RGB, alpha))
                pen.setWidthF(max(1.0, width * scale))
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                painter.setPen(pen)
                painter.drawLines(segments)

    def _paint_nodes(self, painter: QPainter, points: list[QPointF], scale: float) -> None:
        sprite = self._sprite_for(scale)
        half = sprite.width() / 2
        for node, point in zip(self._graph.nodes, points, strict=True):
            painter.setOpacity(self._wave_gain(node.x, NODE_BASE))
            painter.drawPixmap(QPointF(point.x() - half, point.y() - half), sprite)
        painter.setOpacity(1.0)

    def boundingRect(self) -> QRectF:
        return QRectF(0, 0, self.width(), self.height())
