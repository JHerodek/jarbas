"""Item de cena Qt que desenha o rosto com geometria própria (OpenGL via scene graph).

Nós e conexões viram triângulos e linhas em poucas chamadas de desenho, sem um objeto
Qt por nó. O item só recebe configuração (modo leve) e não conhece motores nem voz.
"""

from typing import Any

from PySide6.QtCore import Property, QPointF, QRectF, Signal
from PySide6.QtGui import QColor
from PySide6.QtQml import QmlElement
from PySide6.QtQuick import QQuickItem, QSGFlatColorMaterial, QSGGeometry, QSGGeometryNode, QSGNode

from jarbas.ui.face.graph import FaceGraph, build_face_graph

QML_IMPORT_NAME = "Jarbas.Face"
QML_IMPORT_MAJOR_VERSION = 1
QML_IMPORT_MINOR_VERSION = 0

NODE_COLOR = QColor("#9fd3ff")
NODE_GLOW_COLOR = QColor(159, 211, 255, 70)
EDGE_COLOR = QColor(59, 127, 184, 150)
EDGE_GLOW_COLOR = QColor(59, 127, 184, 40)

NODE_RADIUS = 1.6
NODE_GLOW_RADIUS = 5.0
EDGE_GLOW_WIDTH = 3.0


def _vertices(geometry: QSGGeometry) -> Any:
    """Buffer de vértices Point2D. Os stubs do PySide6 não tipam esse acesso."""
    return geometry.vertexDataAsPoint2D()


@QmlElement
class NeuralFaceItem(QQuickItem):
    lowPowerChanged = Signal()
    nodeCountChanged = Signal()

    def __init__(self, parent: QQuickItem | None = None) -> None:
        super().__init__(parent)
        self._low_power = False
        self._graph: FaceGraph = build_face_graph(low_power=False)
        self._geometry_refs: list[Any] = []
        self.setFlag(QQuickItem.Flag.ItemHasContents, True)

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

    def updatePaintNode(self, old_node: QSGNode | None, _data: Any) -> QSGNode:
        root = old_node if old_node is not None else QSGNode()
        while root.childCount():
            root.removeChildNode(root.firstChild())
        self._geometry_refs.clear()

        width, height = self.width(), self.height()
        if width <= 0 or height <= 0:
            return root

        self._add_edges(root, width, height, EDGE_GLOW_COLOR, EDGE_GLOW_WIDTH)
        self._add_edges(root, width, height, EDGE_COLOR, 1.0)
        self._add_nodes(root, width, height, NODE_GLOW_COLOR, NODE_GLOW_RADIUS)
        self._add_nodes(root, width, height, NODE_COLOR, NODE_RADIUS)
        return root

    def _to_px(self, x: float, y: float, width: float, height: float) -> QPointF:
        return QPointF(x * width, y * height)

    def _add_edges(
        self, root: QSGNode, width: float, height: float, color: QColor, line_width: float
    ) -> None:
        geometry = QSGGeometry(QSGGeometry.defaultAttributes_Point2D(), len(self._graph.edges) * 2)
        geometry.setDrawingMode(QSGGeometry.DrawingMode.DrawLines)
        geometry.setLineWidth(line_width)
        vertices = _vertices(geometry)
        for k, (a, b) in enumerate(self._graph.edges):
            pa = self._graph.nodes[a]
            pb = self._graph.nodes[b]
            vertices[2 * k].set(pa.x * width, pa.y * height)
            vertices[2 * k + 1].set(pb.x * width, pb.y * height)
        self._append_node(root, geometry, color)

    def _add_nodes(
        self, root: QSGNode, width: float, height: float, color: QColor, radius: float
    ) -> None:
        count = self._graph.node_count
        geometry = QSGGeometry(QSGGeometry.defaultAttributes_Point2D(), count * 6)
        geometry.setDrawingMode(QSGGeometry.DrawingMode.DrawTriangles)
        vertices = _vertices(geometry)
        for k, node in enumerate(self._graph.nodes):
            cx, cy = node.x * width, node.y * height
            corners = (
                (cx - radius, cy - radius),
                (cx + radius, cy - radius),
                (cx + radius, cy + radius),
                (cx - radius, cy + radius),
            )
            order = (0, 1, 2, 0, 2, 3)
            for j, idx in enumerate(order):
                vertices[6 * k + j].set(*corners[idx])
        self._append_node(root, geometry, color)

    def _append_node(self, root: QSGNode, geometry: QSGGeometry, color: QColor) -> None:
        material = QSGFlatColorMaterial()
        material.setColor(color)
        node = QSGGeometryNode()
        node.setGeometry(geometry)
        node.setMaterial(material)
        node.setFlag(QSGNode.Flag.OwnsGeometry, False)
        node.setFlag(QSGNode.Flag.OwnsMaterial, False)
        root.appendChildNode(node)
        self._geometry_refs.append((geometry, material))

    def boundingRect(self) -> QRectF:
        return QRectF(0, 0, self.width(), self.height())
