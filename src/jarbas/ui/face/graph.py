"""Grafo de nós do rosto, gerado de forma determinística a partir de pontos-guia.

Coordenadas normalizadas no quadrado unitário (0 a 1), com y crescendo para baixo.
Pontos-guia (contorno, olhos, sobrancelhas, boca) definem a forma; os demais nós
preenchem o interior do contorno em uma espiral de ângulo áureo.
"""

import math
from dataclasses import dataclass
from typing import Literal

Group = Literal["outline", "eye_left", "eye_right", "brow_left", "brow_right", "mouth", "fill"]

NORMAL_NODE_COUNT = 300
LOW_POWER_NODE_COUNT = 120
NEIGHBOURS = 3

FACE_CENTER = (0.5, 0.5)
FACE_RADII = (0.42, 0.46)
GOLDEN_ANGLE = math.pi * (3.0 - math.sqrt(5.0))


@dataclass(frozen=True)
class FaceNode:
    x: float
    y: float
    group: Group


@dataclass(frozen=True)
class FaceGraph:
    nodes: tuple[FaceNode, ...]
    edges: tuple[tuple[int, int], ...]

    @property
    def node_count(self) -> int:
        return len(self.nodes)


@dataclass(frozen=True)
class _GuideCounts:
    outline: int
    eye: int
    brow: int
    mouth: int


_NORMAL_GUIDES = _GuideCounts(outline=60, eye=16, brow=10, mouth=24)
_LOW_POWER_GUIDES = _GuideCounts(outline=30, eye=8, brow=5, mouth=12)


def node_count(low_power: bool = False) -> int:
    """Número de nós do modo escolhido (spec: 300 no normal, 120 no leve)."""
    return LOW_POWER_NODE_COUNT if low_power else NORMAL_NODE_COUNT


def _ellipse(
    center: tuple[float, float],
    radii: tuple[float, float],
    count: int,
    start: float = 0.0,
    end: float = 2 * math.pi,
    group: Group = "outline",
) -> list[FaceNode]:
    """Pontos igualmente espaçados em um arco de elipse; `end` é excluído se o arco for completo."""
    full = math.isclose(end - start, 2 * math.pi)
    steps = count if full else count - 1
    points: list[FaceNode] = []
    for i in range(count):
        t = start + (end - start) * (i / steps if steps else 0.0)
        points.append(
            FaceNode(
                x=center[0] + radii[0] * math.cos(t),
                y=center[1] + radii[1] * math.sin(t),
                group=group,
            )
        )
    return points


def _guide_nodes(counts: _GuideCounts) -> list[FaceNode]:
    cx, cy = FACE_CENTER
    nodes: list[FaceNode] = []
    nodes += _ellipse((cx, cy), FACE_RADII, counts.outline, group="outline")
    nodes += _ellipse((0.36, 0.42), (0.07, 0.07), counts.eye, group="eye_left")
    nodes += _ellipse((0.64, 0.42), (0.07, 0.07), counts.eye, group="eye_right")
    # Sobrancelhas: arcos acima de cada olho.
    nodes += _ellipse(
        (0.36, 0.42),
        (0.11, 0.11),
        counts.brow,
        start=math.radians(210),
        end=math.radians(330),
        group="brow_left",
    )
    nodes += _ellipse(
        (0.64, 0.42),
        (0.11, 0.11),
        counts.brow,
        start=math.radians(210),
        end=math.radians(330),
        group="brow_right",
    )
    nodes += _ellipse((cx, 0.66), (0.16, 0.05), counts.mouth, group="mouth")
    return nodes


def _fill_nodes(count: int) -> list[FaceNode]:
    """Espiral de ângulo áureo dentro do contorno, sem sorteio: sempre o mesmo resultado."""
    cx, cy = FACE_CENTER
    rx, ry = FACE_RADII[0] * 0.9, FACE_RADII[1] * 0.9
    nodes: list[FaceNode] = []
    for i in range(count):
        radius = math.sqrt((i + 0.5) / count)
        angle = i * GOLDEN_ANGLE
        nodes.append(
            FaceNode(
                x=cx + rx * radius * math.cos(angle),
                y=cy + ry * radius * math.sin(angle),
                group="fill",
            )
        )
    return nodes


def _curve_edges(nodes: list[FaceNode]) -> set[tuple[int, int]]:
    """Liga pontos consecutivos de cada curva guia (contorno fechado, arcos e olhos)."""
    edges: set[tuple[int, int]] = set()
    for i in range(len(nodes) - 1):
        a, b = nodes[i], nodes[i + 1]
        if a.group == b.group:
            edges.add((i, i + 1))
    # Fecha os anéis completos: último ponto com o primeiro do mesmo grupo.
    for group in ("outline", "eye_left", "eye_right", "mouth"):
        idx = [i for i, n in enumerate(nodes) if n.group == group]
        if len(idx) > 2:
            edges.add((min(idx[0], idx[-1]), max(idx[0], idx[-1])))
    return edges


def _nearest_edges(nodes: list[FaceNode], k: int) -> set[tuple[int, int]]:
    """Cada nó liga aos k vizinhos mais próximos; empates resolvidos pelo índice."""
    edges: set[tuple[int, int]] = set()
    for i, a in enumerate(nodes):
        ranked = sorted(
            (j for j in range(len(nodes)) if j != i),
            key=lambda j: ((nodes[j].x - a.x) ** 2 + (nodes[j].y - a.y) ** 2, j),
        )
        for j in ranked[:k]:
            edges.add((min(i, j), max(i, j)))
    return edges


def build_face_graph(low_power: bool = False) -> FaceGraph:
    """Gera o grafo do rosto no modo normal ou leve. Mesma entrada, mesma saída."""
    counts = _LOW_POWER_GUIDES if low_power else _NORMAL_GUIDES
    guide = _guide_nodes(counts)
    total = node_count(low_power)
    if len(guide) > total:
        raise ValueError("pontos-guia excedem o número de nós do modo")
    nodes = guide + _fill_nodes(total - len(guide))
    edges = _curve_edges(nodes) | _nearest_edges(nodes, NEIGHBOURS)
    return FaceGraph(nodes=tuple(nodes), edges=tuple(sorted(edges)))
