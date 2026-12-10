"""Item de cena Qt que desenha o rosto com geometria própria (OpenGL via scene graph).

Nós e conexões viram triângulos e linhas em poucas chamadas de desenho, sem um objeto
Qt por nó. O item recebe estado e amplitude e avança a animação com `advance(dt)`,
chamado pela tela a cada quadro. Não conhece motores nem voz.
"""

import ctypes
import logging
import struct
from typing import Any

from PySide6.QtCore import Property, QRectF, Signal, Slot
from PySide6.QtQml import QmlElement
from PySide6.QtQuick import (
    QQuickItem,
    QSGGeometry,
    QSGGeometryNode,
    QSGNode,
    QSGVertexColorMaterial,
)

from jarbas.ui.face.animation import (
    clamp_amplitude,
    idle_pulse,
    is_valid_state,
    mouth_offset,
    ramp_towards,
    thinking_wave,
)
from jarbas.ui.face.graph import FaceGraph, build_face_graph

log = logging.getLogger(__name__)

QML_IMPORT_NAME = "Jarbas.Face"
QML_IMPORT_MAJOR_VERSION = 1
QML_IMPORT_MINOR_VERSION = 0

NODE_RGB = (159, 211, 255)
EDGE_RGB = (59, 127, 184)
NODE_RADIUS = 1.6
NODE_GLOW_RADIUS = 5.0
EDGE_GLOW_WIDTH = 3.0

# Brilho base de cada camada (0 a 1), antes do pulso e da onda.
NODE_BASE = 0.55
NODE_GLOW_BASE = 0.18
EDGE_BASE = 0.35
EDGE_GLOW_BASE = 0.10


def _premultiplied(rgb: tuple[int, int, int], brightness: float) -> tuple[int, int, int, int]:
    """Cor com alfa = brilho, já multiplicada pelo alfa (exigido pelo material de cor)."""
    a = max(0.0, min(1.0, brightness))
    return (
        round(rgb[0] * a),
        round(rgb[1] * a),
        round(rgb[2] * a),
        round(255 * a),
    )


@QmlElement
class NeuralFaceItem(QQuickItem):
    lowPowerChanged = Signal()
    nodeCountChanged = Signal()
    faceStateChanged = Signal()
    amplitudeChanged = Signal()

    def __init__(self, parent: QQuickItem | None = None) -> None:
        super().__init__(parent)
        self._low_power = False
        self._graph: FaceGraph = build_face_graph(low_power=False)
        self._face_state = "idle"
        self._amplitude = 0.0
        self._time = 0.0
        self._thinking_weight = 0.0
        self._speaking_weight = 0.0
        self._geometry_refs: list[Any] = []
        self.setFlag(QQuickItem.Flag.ItemHasContents, True)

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

    def updatePaintNode(self, old_node: QSGNode | None, _data: Any) -> QSGNode:
        root = old_node if old_node is not None else QSGNode()
        while root.childCount():
            root.removeChildNode(root.firstChild())
        self._geometry_refs.clear()

        width, height = self.width(), self.height()
        if width <= 0 or height <= 0:
            return root

        positions = self._positions()
        self._add_edges(root, positions, width, height, EDGE_GLOW_WIDTH, EDGE_GLOW_BASE)
        self._add_edges(root, positions, width, height, 1.0, EDGE_BASE)
        self._add_nodes(root, positions, width, height, NODE_GLOW_RADIUS, NODE_GLOW_BASE)
        self._add_nodes(root, positions, width, height, NODE_RADIUS, NODE_BASE)
        return root

    def _positions(self) -> list[tuple[float, float]]:
        amp = self._amplitude * self._speaking_weight
        return [(n.x, n.y + mouth_offset(n, amp)) for n in self._graph.nodes]

    def _pulse(self) -> float:
        """Pulso do estado ocioso; some aos poucos quando outro estado assume."""
        return idle_pulse(self._time) * (1.0 - max(self._thinking_weight, self._speaking_weight))

    def _node_brightness(self, x: float, base: float) -> float:
        wave = thinking_wave(x, self._time) * self._thinking_weight
        return base * (0.6 + 0.4 * self._pulse()) + 0.35 * wave

    def _edge_brightness(self, mid_x: float, base: float) -> float:
        wave = thinking_wave(mid_x, self._time) * self._thinking_weight
        return base * (0.6 + 0.4 * self._pulse()) + 0.4 * wave

    def _add_edges(
        self,
        root: QSGNode,
        positions: list[tuple[float, float]],
        width: float,
        height: float,
        line_width: float,
        base: float,
    ) -> None:
        geometry = QSGGeometry(
            QSGGeometry.defaultAttributes_ColoredPoint2D(), len(self._graph.edges) * 2
        )
        geometry.setDrawingMode(QSGGeometry.DrawingMode.DrawLines)
        geometry.setLineWidth(line_width)
        vertices: list[tuple[float, float, Any]] = []
        for a, b in self._graph.edges:
            mid_x = (positions[a][0] + positions[b][0]) / 2
            color = _premultiplied(EDGE_RGB, self._edge_brightness(mid_x, base))
            for idx in (a, b):
                px, py = positions[idx]
                vertices.append((px * width, py * height, color))
        _write_colored_vertices(geometry, vertices)
        self._append_node(root, geometry)

    def _add_nodes(
        self,
        root: QSGNode,
        positions: list[tuple[float, float]],
        width: float,
        height: float,
        radius: float,
        base: float,
    ) -> None:
        count = self._graph.node_count
        geometry = QSGGeometry(QSGGeometry.defaultAttributes_ColoredPoint2D(), count * 6)
        geometry.setDrawingMode(QSGGeometry.DrawingMode.DrawTriangles)
        vertices: list[tuple[float, float, Any]] = []
        order = (0, 1, 2, 0, 2, 3)
        for k in range(count):
            px, py = positions[k]
            color = _premultiplied(NODE_RGB, self._node_brightness(px, base))
            cx, cy = px * width, py * height
            corners = (
                (cx - radius, cy - radius),
                (cx + radius, cy - radius),
                (cx + radius, cy + radius),
                (cx - radius, cy + radius),
            )
            for idx in order:
                vertices.append((corners[idx][0], corners[idx][1], color))
        _write_colored_vertices(geometry, vertices)
        self._append_node(root, geometry)

    def _append_node(self, root: QSGNode, geometry: QSGGeometry) -> None:
        material = QSGVertexColorMaterial()
        node = QSGGeometryNode()
        node.setGeometry(geometry)
        node.setMaterial(material)
        node.setFlag(QSGNode.Flag.OwnsGeometry, False)
        node.setFlag(QSGNode.Flag.OwnsMaterial, False)
        root.appendChildNode(node)
        self._geometry_refs.append((geometry, material))

    def boundingRect(self) -> QRectF:
        return QRectF(0, 0, self.width(), self.height())


# Mesmo layout de QSGGeometry::ColoredPoint2D: x, y (float) e r, g, b, a (bytes).
_COLORED_POINT = struct.Struct("<ffBBBB")


def _write_colored_vertices(
    geometry: QSGGeometry, vertices: list[tuple[float, float, Any]]
) -> None:
    """Copia os vértices (x, y, cor premultiplicada) para o buffer da geometria de uma vez.

    O PySide6 expõe só o primeiro vértice como objeto; o buffer inteiro é escrito pelo endereço.
    """
    assert geometry.vertexCount() == len(vertices), "contagem de vértices não bate com a geometria"
    payload = bytearray(_COLORED_POINT.size * len(vertices))
    for k, (x, y, color) in enumerate(vertices):
        _COLORED_POINT.pack_into(payload, k * _COLORED_POINT.size, x, y, *color)
    ctypes.memmove(int(geometry.vertexData()), bytes(payload), len(payload))
