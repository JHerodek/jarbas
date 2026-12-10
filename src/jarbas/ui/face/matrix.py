"""Rosto feito de chuva de código, como a cena do filme *Matrix*: o rosto surge da própria chuva.

Uma grade densa de glifos cai em colunas (cabeça clara, rastro verde que apaga, glifos
trocando). Onde há um rosto em 3D, iluminado de cima e da frente, o código fica mais forte;
olhos, sob o nariz e boca ficam na sombra. Fora do rosto, só a chuva de fundo, fraca.

Tudo aqui é puro (numpy, sem Qt) e determinístico: a mesma entrada dá sempre o mesmo quadro.
Coordenadas: a grade tem `rows` x `cols` células; x e y normalizados vão de 0 a 1.
"""

import math
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

import numpy as np
from numpy.typing import NDArray

Floats = NDArray[np.float32]
# As contas intermediárias misturam float32 e float64; o tipo exato não importa para elas.
AnyFloats = NDArray[np.floating[Any]]
UInts = NDArray[np.uint32]

# Katakana de meia largura (como no filme) e dígitos; o "0" e o "1" aparecem mais.
KATAKANA = "ﾊﾐﾋｰｳｼﾅﾓﾆｻﾜﾂｵﾘｱﾎﾃﾏｹﾒｴｶｷﾑﾕﾗｾﾈｽﾀﾇﾍ"
GLYPHS = KATAKANA + "0123456789" + "01Z:<>"
# Parte dos katakana é desenhada espelhada, como na chuva original.
MIRRORED = frozenset(range(0, len(KATAKANA), 2))


@dataclass(frozen=True)
class GridSpec:
    cols: int
    rows: int
    cell_w: int  # pixels de uma célula na imagem interna
    cell_h: int

    @property
    def aspect(self) -> float:
        return (self.cols * self.cell_w) / (self.rows * self.cell_h)


GRID_NORMAL = GridSpec(cols=128, rows=56, cell_w=5, cell_h=8)
GRID_LOW_POWER = GridSpec(cols=80, rows=32, cell_w=8, cell_h=14)
FACE_ASPECT = GRID_NORMAL.aspect  # os dois modos têm a mesma imagem interna, 640 x 448

# Duas gotas por coluna, para a chuva ficar densa.
DROPS_PER_COLUMN = 2
BACKGROUND_GLOW = 0.035  # brilho mínimo dos glifos fora do rosto
BACKGROUND_RAIN = 0.28  # força da chuva fora do rosto
FACE_BASE = 0.72  # brilho dos glifos do rosto fora do rastro, multiplicado pela luz

# Rosto, em coordenadas (x centrado, y) com x medido na mesma escala de y.
HEAD_CENTER_Y = 0.43
HEAD_RX = 0.215
HEAD_RY = 0.35
MOUTH_V = 0.6  # linha da boca, em coordenadas da cabeça (-1 topo, 1 queixo)
MOUTH_CLOSED_SIGMA = 0.035
MOUTH_OPEN_SIGMA = 0.16  # altura extra da sombra da boca com amplitude 1
MAX_MOUTH_OPEN = MOUTH_OPEN_SIGMA * HEAD_RY  # abertura máxima, em altura normalizada


@dataclass(frozen=True)
class Figure:
    """Tudo o que não muda entre quadros num modo: grade, luz do rosto e sementes."""

    grid: GridSpec
    light: Floats = field(repr=False)  # (rows, cols): luz do rosto sem a boca, 0 a 1
    mouth_u: Floats = field(repr=False)  # (rows, cols): distância horizontal à boca
    mouth_v: Floats = field(repr=False)  # (rows, cols): distância vertical à boca
    speed: Floats = field(repr=False)  # (drops, cols): linhas por segundo
    trail: Floats = field(repr=False)
    cycle: Floats = field(repr=False)
    phase: Floats = field(repr=False)
    depth: Floats = field(repr=False)  # (cols,): colunas "mais fundas" são mais fracas
    seed: UInts = field(repr=False)  # (rows, cols): semente do glifo da célula
    rate: Floats = field(repr=False)  # (rows, cols): trocas de glifo por segundo

    @property
    def cell_count(self) -> int:
        return self.grid.rows * self.grid.cols


def mix(*values: UInts) -> UInts:
    """Hash inteiro vetorizado (FNV-1a com mistura final), em uint32 que dá a volta."""
    h = np.full(np.shape(values[0]), 2166136261, dtype=np.uint32)
    for value in values:
        h = (h ^ np.asarray(value, dtype=np.uint32)) * np.uint32(16777619)
    h ^= h >> np.uint32(15)
    h *= np.uint32(0x2C1B3C6D)
    h ^= h >> np.uint32(12)
    return h


def _gauss(x: AnyFloats, sigma: float) -> Floats:
    return np.asarray(np.exp(-0.5 * (x / sigma) ** 2), dtype=np.float32)


def _head_coords(grid: GridSpec) -> tuple[Floats, Floats]:
    """Coordenadas da cabeça para cada célula: u (-1 a 1 na largura) e v (-1 topo, 1 queixo)."""
    ys = (np.arange(grid.rows, dtype=np.float32) + 0.5) / grid.rows
    xs = (np.arange(grid.cols, dtype=np.float32) + 0.5) / grid.cols
    px = (xs[None, :] - 0.5) * grid.aspect
    py = ys[:, None] - HEAD_CENTER_Y
    v = np.broadcast_to(py / HEAD_RY, (grid.rows, grid.cols)).astype(np.float32)
    # O queixo afina: a largura cai na metade de baixo.
    taper = 1.0 - 0.3 * np.clip(v, 0.0, 1.0) ** 2
    u = (px / (HEAD_RX * taper)).astype(np.float32)
    return u, v


def _height_map(grid: GridSpec) -> Floats:
    """Relevo (z) da figura: cabeça com traços do rosto, pescoço e ombros."""
    u, v = _head_coords(grid)
    q = 1.0 - u**2 - v**2
    head = np.sqrt(np.clip(q, 0.0, None))
    au = np.abs(u)
    head = head + (
        0.10 * _gauss(v + 0.2, 0.07) * _gauss(au - 0.38, 0.28)  # sobrancelhas
        - 0.22 * _gauss(au - 0.38, 0.15) * _gauss(v + 0.04, 0.1)  # órbitas dos olhos
        + 0.24 * _gauss(u, 0.09) * np.clip((v + 0.1) / 0.5, 0.0, 1.0) * (v < 0.42)  # nariz
        + 0.12 * _gauss(u, 0.16) * _gauss(v - 0.38, 0.06)  # ponta do nariz
        + 0.08 * _gauss(au - 0.52, 0.14) * _gauss(v - 0.22, 0.12)  # maçãs do rosto
        + 0.07 * _gauss(u, 0.2) * _gauss(v - 0.86, 0.08)  # queixo
    ) * (q > 0)

    ys = (np.arange(grid.rows, dtype=np.float32) + 0.5) / grid.rows
    xs = (np.arange(grid.cols, dtype=np.float32) + 0.5) / grid.cols
    px = (xs[None, :] - 0.5) * grid.aspect
    py = np.broadcast_to(ys[:, None], (grid.rows, grid.cols))
    neck_half = 0.1
    neck = np.sqrt(np.clip(1.0 - (px / neck_half) ** 2, 0.0, None)) * 0.55 * (py > 0.68)
    shoulders_q = 1.0 - (px / 0.62) ** 2 - ((py - 1.12) / 0.3) ** 2
    shoulders = np.sqrt(np.clip(shoulders_q, 0.0, None)) * 0.8
    return np.asarray(np.maximum(np.maximum(head, neck), shoulders), dtype=np.float32)


def _lighting(z: Floats) -> Floats:
    """Luz difusa vinda de cima, da esquerda e da frente, com sombra nos olhos e sob o nariz."""
    dz_dy, dz_dx = np.gradient(z * 6.0)
    normal = np.stack([-dz_dx, -dz_dy, np.ones_like(z)])
    normal /= np.linalg.norm(normal, axis=0)
    light = np.array([-0.35, -0.55, 0.76], dtype=np.float32)
    light /= np.linalg.norm(light)
    diffuse = np.clip(np.tensordot(light, normal, axes=1), 0.0, 1.0)
    inside = np.clip(z * 4.0, 0.0, 1.0)  # borda suave da figura
    shade = (0.1 + 0.9 * diffuse**2.2) * inside
    return np.asarray(shade, dtype=np.float32)


@lru_cache(maxsize=2)
def _build(low_power: bool) -> Figure:
    grid = GRID_LOW_POWER if low_power else GRID_NORMAL
    z = _height_map(grid)
    light = _lighting(z)
    u, v = _head_coords(grid)
    # Sombra fixa dos olhos e sob o nariz (o relevo sozinho não escurece o bastante).
    au = np.abs(u)
    light *= 1.0 - 0.9 * _gauss(au - 0.36, 0.14) * _gauss(v + 0.03, 0.075)
    light *= 1.0 - 0.6 * _gauss(u, 0.22) * _gauss(v - 0.47, 0.04)
    light /= max(float(light.max()), 1e-6)  # a parte mais iluminada chega a 1

    rng = np.random.default_rng(0x4A41)  # semente fixa: o rosto é sempre o mesmo
    shape = (DROPS_PER_COLUMN, grid.cols)
    rows = grid.rows
    trail = rng.uniform(rows * 0.25, rows * 0.7, shape)
    return Figure(
        grid=grid,
        light=light.astype(np.float32),
        mouth_u=u,
        mouth_v=(v - MOUTH_V).astype(np.float32),
        speed=(rng.uniform(0.18, 0.44, shape) * rows).astype(np.float32),
        trail=trail.astype(np.float32),
        cycle=(rows + trail + rng.uniform(2.0, rows * 0.9, shape)).astype(np.float32),
        phase=rng.uniform(0.0, rows * 2.0, shape).astype(np.float32),
        depth=rng.uniform(0.55, 1.0, grid.cols).astype(np.float32),
        seed=rng.integers(0, 2**31, (rows, grid.cols)).astype(np.uint32),
        rate=(
            rng.uniform(0.3, 2.0, (rows, grid.cols))
            * np.where(rng.random((rows, grid.cols)) < 0.15, 6.0, 1.0)
        ).astype(np.float32),
    )


def build_figure(low_power: bool = False) -> Figure:
    """Figura do modo normal ou leve. Mesma entrada, mesma saída."""
    return _build(low_power)


def face_light(figure: Figure, mouth_open: float) -> Floats:
    """Luz do rosto com a boca: fechada é uma linha escura; aberta, uma sombra mais alta."""
    sigma = MOUTH_CLOSED_SIGMA + MOUTH_OPEN_SIGMA * min(1.0, max(0.0, mouth_open))
    width = 0.3 + 0.06 * mouth_open
    mouth = _gauss(figure.mouth_u, width) * _gauss(figure.mouth_v - sigma * 0.4, sigma)
    return (figure.light * (1.0 - 0.85 * mouth)).astype(np.float32)


def rain(figure: Figure, clock: float) -> tuple[Floats, Floats]:
    """Rastro (0 a 1) e cabeças (0 ou 1) da chuva em cada célula, no relógio da chuva."""
    rows = np.arange(figure.grid.rows, dtype=np.float32)[None, :, None]
    head = np.mod(figure.phase + figure.speed * clock, figure.cycle)[:, None, :]
    distance = head - rows  # (drops, rows, cols)
    trail = figure.trail[:, None, :]
    in_trail = (distance >= 1.0) & (distance < trail)
    fade = np.where(in_trail, np.clip(1.0 - distance / trail, 0.0, 1.0) ** 1.3, 0.0)
    heads = (distance >= 0.0) & (distance < 1.0)
    return fade.max(axis=0).astype(np.float32), heads.any(axis=0).astype(np.float32)


def glyph_indices(figure: Figure, clock: float) -> UInts:
    """Índice em `GLYPHS` de cada célula; algumas células trocam rápido, a maioria devagar."""
    tick = np.floor(figure.rate * clock).astype(np.uint32)
    return mix(figure.seed, tick) % np.uint32(len(GLYPHS))


def frame(
    figure: Figure, clock: float, *, mouth_open: float, wave: Floats | None = None
) -> tuple[Floats, Floats]:
    """Brilho verde e branco (0 a 1) de cada célula no quadro.

    `wave`, se dada, é um ganho por coluna (onda de brilho do estado `thinking`).
    """
    light = face_light(figure, mouth_open)
    fade, heads = rain(figure, clock)
    background = figure.depth[None, :] * (BACKGROUND_GLOW + BACKGROUND_RAIN * fade)
    on_face = light**1.15 * (FACE_BASE + (1.0 - FACE_BASE) * fade)
    green = np.maximum(background, on_face)
    white = heads * (0.35 + 0.65 * np.maximum(light, figure.depth[None, :] * 0.6))
    # Realce quase branco nas partes mais iluminadas do rosto (testa, nariz, maçãs).
    highlight = np.clip((light - 0.72) / 0.28, 0.0, 1.0) * (0.25 + 0.45 * fade)
    white = np.maximum(white, highlight)
    if wave is not None:
        green = green * wave[None, :]
    return np.clip(green, 0.0, 1.0).astype(np.float32), np.clip(white, 0.0, 1.0).astype(np.float32)


def mean_light(figure: Figure, mouth_open: float, box: tuple[float, float, float, float]) -> float:
    """Luz média do rosto numa caixa (x0, y0, x1, y1) normalizada. Usada nos testes."""
    light = face_light(figure, mouth_open)
    rows, cols = light.shape
    x0, y0, x1, y1 = box
    r0, r1 = math.floor(y0 * rows), max(math.floor(y0 * rows) + 1, math.ceil(y1 * rows))
    c0, c1 = math.floor(x0 * cols), max(math.floor(x0 * cols) + 1, math.ceil(x1 * cols))
    return float(light[r0:r1, c0:c1].mean())


def mouth_box() -> tuple[float, float, float, float]:
    """Caixa normalizada em volta da boca."""
    cy = HEAD_CENTER_Y + MOUTH_V * HEAD_RY
    return (0.47, cy - 0.01, 0.53, cy + 0.05)


def eye_boxes() -> tuple[tuple[float, float, float, float], ...]:
    """Caixas normalizadas em volta dos dois olhos (para testes)."""
    cy = HEAD_CENTER_Y - 0.03 * HEAD_RY
    dx = 0.38 * HEAD_RX / FACE_ASPECT
    return tuple(
        (0.5 + s * dx - 0.015, cy - 0.015, 0.5 + s * dx + 0.015, cy + 0.015) for s in (-1, 1)
    )
