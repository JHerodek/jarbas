"""Grafo do rosto: malha triangulada de uma cabeça, gerada de forma determinística.

Os pontos de referência (silhueta com orelhas, sobrancelhas, olhos com íris, nariz e lábios)
são desenhados à mão. Os demais nós preenchem o interior numa grade hexagonal levemente
deslocada, longe dos traços. As conexões vêm de uma triangulação de Delaunay, mais as
linhas dos próprios traços (para o contorno dos olhos, nariz e boca nunca falhar).

Coordenadas normalizadas (0 a 1), y para baixo, sobre uma tela de `FACE_WIDTH` x
`FACE_HEIGHT` unidades; o desenho respeita `FACE_ASPECT` para o rosto não deformar.
No modo leve, os traços de detalhe somem e a grade fica mais espaçada. Sem sorteio:
a mesma entrada dá sempre o mesmo grafo.
"""

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

Group = Literal[
    "outline", "eye_left", "eye_right", "brow_left", "brow_right", "nose", "mouth", "fill"
]

FACE_WIDTH = 500.0
FACE_HEIGHT = 600.0
FACE_ASPECT = FACE_WIDTH / FACE_HEIGHT

# Tetos de nós por modo (spec do rosto).
MAX_NODES_NORMAL = 500
MAX_NODES_LOW_POWER = 160

CENTER_X = 250.0
# Linha central da boca (unidade da tela) e meia altura: usadas pela animação da fala.
MOUTH_CENTER = 447.0
MOUTH_HALF_HEIGHT = 21.0

GRID_SPACING_NORMAL = 20.0
GRID_SPACING_LOW_POWER = 44.0

Point = tuple[float, float]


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
class _Stroke:
    """Um traço do rosto: pontos em ordem, ligados em sequência (e fechados, se `closed`)."""

    group: Group
    points: tuple[Point, ...]
    closed: bool = False
    detail: bool = False  # traço de detalhe: some no modo leve


def _right(*offsets: Point) -> list[Point]:
    """Pontos do lado direito do rosto a partir de (deslocamento do centro, y)."""
    return [(CENTER_X + dx, y) for dx, y in offsets]


def _left(points: list[Point]) -> list[Point]:
    """Espelha pontos do lado direito para o esquerdo."""
    return [(2 * CENTER_X - x, y) for x, y in points]


def _silhouette() -> list[Point]:
    """Contorno da cabeça com orelhas, do topo ao queixo pela direita e de volta pela esquerda."""
    half = _right(
        (0, 50), (60, 58), (105, 80), (132, 115), (145, 160), (150, 215), (150, 256),
        (172, 268), (186, 285), (188, 312), (181, 342), (168, 372), (154, 392),
        (140, 421), (126, 455), (101, 490), (66, 524), (31, 549), (0, 558),
    )  # fmt: skip
    return half + _left(half[-2:0:-1])


def _eye(cx: float, cy: float, group: Group) -> list[_Stroke]:
    lid = tuple(
        (cx + dx, cy + dy)
        for dx, dy in (
            (-34, 3), (-18, -9), (0, -12), (18, -9), (34, 3), (18, 9), (0, 11), (-18, 9),
        )
    )  # fmt: skip
    iris = tuple(
        (cx + 10 * math.cos(math.radians(a)), cy + 10 * math.sin(math.radians(a)))
        for a in range(0, 360, 60)
    )
    return [
        _Stroke(group, lid, closed=True),
        _Stroke(group, iris, closed=True, detail=True),
        _Stroke(group, ((cx, cy),)),
    ]


def _brow(points_upper: list[Point], points_lower: list[Point], group: Group) -> list[_Stroke]:
    return [
        _Stroke(group, tuple(points_upper)),
        _Stroke(group, tuple(points_lower), detail=True),
    ]


def _strokes() -> list[_Stroke]:
    silhouette = _silhouette()
    strokes = [_Stroke("outline", tuple(silhouette), closed=True)]

    ear_inner = _right((166, 290), (172, 320), (163, 350))
    strokes.append(_Stroke("outline", tuple(ear_inner), detail=True))
    strokes.append(_Stroke("outline", tuple(_left(ear_inner)), detail=True))

    brow_up = _right((28, 258), (52, 247), (80, 242), (108, 245), (128, 256))
    brow_low = _right((34, 266), (56, 258), (80, 254), (104, 257), (120, 265))
    strokes += _brow(brow_up, brow_low, "brow_right")
    strokes += _brow(_left(brow_up), _left(brow_low), "brow_left")

    strokes += _eye(CENTER_X + 67, 290, "eye_right")
    strokes += _eye(CENTER_X - 67, 290, "eye_left")

    bridge = tuple((CENTER_X, y) for y in (284, 318, 352, 384, 408))
    wing = _right((11, 318), (17, 350), (27, 378), (35, 392), (24, 401), (11, 405))
    strokes.append(_Stroke("nose", bridge))
    strokes.append(_Stroke("nose", tuple(wing) + ((CENTER_X, 408),)))
    strokes.append(_Stroke("nose", tuple(_left(wing)) + ((CENTER_X, 408),)))

    # Boca. Cantos e linha central ficam parados; lábio superior sobe e o inferior desce.
    upper_outer = _right((52, 443), (36, 438), (16, 433))
    lower_outer = _right((44, 458), (22, 465))
    ring = (
        _right((62, MOUTH_CENTER))
        + upper_outer
        + [(CENTER_X, 435)]
        + _left(upper_outer[::-1])
        + _left(_right((62, MOUTH_CENTER)))
        + _left(lower_outer)
        + [(CENTER_X, 468)]
        + lower_outer[::-1]
    )
    strokes.append(_Stroke("mouth", tuple(ring), closed=True))
    inner_upper = _right((42, 446), (20, 445))
    inner_lower = _right((42, 449), (20, 450))
    strokes.append(
        _Stroke(
            "mouth", tuple(_left(inner_upper) + [(CENTER_X, 444)] + inner_upper[::-1]), detail=True
        )
    )
    strokes.append(
        _Stroke(
            "mouth", tuple(_left(inner_lower) + [(CENTER_X, 450)] + inner_lower[::-1]), detail=True
        )
    )
    return strokes


def _inside(polygon: list[Point], x: float, y: float) -> bool:
    inside = False
    j = len(polygon) - 1
    for i, (xi, yi) in enumerate(polygon):
        xj, yj = polygon[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _segment_distance(px: float, py: float, a: Point, b: Point) -> float:
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy or 1.0)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _fill_points(polygon: list[Point], landmarks: list[Point], spacing: float) -> list[Point]:
    """Grade hexagonal com deslocamento determinístico, longe do contorno e dos traços."""
    row_height = spacing * math.sqrt(3) / 2
    edge_clear = spacing * 0.7
    landmark_clear = spacing * 0.95
    points: list[Point] = []
    row = 0
    y = 55.0
    while y < 565.0:
        x = CENTER_X - 200.0 + (spacing / 2 if row % 2 else 0.0)
        col = 0
        while x < CENTER_X + 200.0:
            jx = spacing * 0.16 * math.sin(12.9898 * row + 78.233 * col)
            jy = spacing * 0.16 * math.cos(39.3468 * row + 11.135 * col)
            px, py = x + jx, y + jy
            if (
                _inside(polygon, px, py)
                and min(
                    _segment_distance(px, py, polygon[k - 1], polygon[k])
                    for k in range(len(polygon))
                )
                >= edge_clear
                and min(math.hypot(px - lx, py - ly) for lx, ly in landmarks) >= landmark_clear
            ):
                points.append((px, py))
            x += spacing
            col += 1
        y += row_height
        row += 1
    return points


def _circumcircle(a: Point, b: Point, c: Point) -> tuple[float, float, float] | None:
    d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    if abs(d) < 1e-12:
        return None
    a2, b2, c2 = a[0] ** 2 + a[1] ** 2, b[0] ** 2 + b[1] ** 2, c[0] ** 2 + c[1] ** 2
    ux = (a2 * (b[1] - c[1]) + b2 * (c[1] - a[1]) + c2 * (a[1] - b[1])) / d
    uy = (a2 * (c[0] - b[0]) + b2 * (a[0] - c[0]) + c2 * (b[0] - a[0])) / d
    return ux, uy, (a[0] - ux) ** 2 + (a[1] - uy) ** 2


def _delaunay(points: list[Point]) -> list[tuple[int, int, int]]:
    """Triangulação de Delaunay (Bowyer–Watson). Deslocamentos minúsculos e fixos evitam
    pontos colineares ou co-circulares exatos."""
    pts = [
        (x + 0.013 * math.sin(12.9898 * i), y + 0.017 * math.cos(78.233 * i))
        for i, (x, y) in enumerate(points)
    ]
    n = len(pts)
    big = 4000.0
    pts += [(CENTER_X, -big), (CENTER_X - big, big), (CENTER_X + big, big)]
    triangles: dict[tuple[int, int, int], tuple[float, float, float]] = {}
    root = (n, n + 1, n + 2)
    circle = _circumcircle(pts[n], pts[n + 1], pts[n + 2])
    assert circle is not None
    triangles[root] = circle
    for i in range(n):
        px, py = pts[i]
        bad = [t for t, (cx, cy, r2) in triangles.items() if (px - cx) ** 2 + (py - cy) ** 2 < r2]
        boundary: dict[tuple[int, int], int] = {}
        for a, b, c in bad:
            for u, v in ((a, b), (b, c), (c, a)):
                key = (min(u, v), max(u, v))
                boundary[key] = boundary.get(key, 0) + 1
        for t in bad:
            del triangles[t]
        for (u, v), count in boundary.items():
            if count != 1:
                continue
            circ = _circumcircle(pts[u], pts[v], pts[i])
            if circ is not None:
                triangles[(u, v, i)] = circ
    return [t for t in triangles if max(t) < n]


@lru_cache(maxsize=2)
def _build(low_power: bool) -> FaceGraph:
    strokes = [s for s in _strokes() if not (low_power and s.detail)]
    nodes: list[FaceNode] = []
    edges: set[tuple[int, int]] = set()
    for stroke in strokes:
        first = len(nodes)
        nodes += [FaceNode(x / FACE_WIDTH, y / FACE_HEIGHT, stroke.group) for x, y in stroke.points]
        last = len(nodes) - 1
        edges |= {(i, i + 1) for i in range(first, last)}
        if stroke.closed and last > first + 1:
            edges.add((first, last))

    polygon = _silhouette()
    landmarks = [(n.x * FACE_WIDTH, n.y * FACE_HEIGHT) for n in nodes]
    spacing = GRID_SPACING_LOW_POWER if low_power else GRID_SPACING_NORMAL
    for x, y in _fill_points(polygon, landmarks, spacing):
        nodes.append(FaceNode(x / FACE_WIDTH, y / FACE_HEIGHT, "fill"))

    pixels = [(n.x * FACE_WIDTH, n.y * FACE_HEIGHT) for n in nodes]
    for a, b, c in _delaunay(pixels):
        mx = (pixels[a][0] + pixels[b][0] + pixels[c][0]) / 3
        my = (pixels[a][1] + pixels[b][1] + pixels[c][1]) / 3
        if _inside(polygon, mx, my):
            edges |= {(min(a, b), max(a, b)), (min(b, c), max(b, c)), (min(a, c), max(a, c))}

    limit = MAX_NODES_LOW_POWER if low_power else MAX_NODES_NORMAL
    if len(nodes) > limit:
        raise ValueError(f"o rosto tem {len(nodes)} nós; o máximo do modo é {limit}")
    return FaceGraph(nodes=tuple(nodes), edges=tuple(sorted(edges)))


def build_face_graph(low_power: bool = False) -> FaceGraph:
    """Grafo do rosto no modo normal ou leve. Mesma entrada, mesma saída."""
    return _build(low_power)
