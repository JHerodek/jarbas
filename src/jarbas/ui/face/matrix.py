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
FACE_GLOW = 0.3  # brilho próprio da figura, por baixo dos glifos

# Rosto de um mordomo idoso (traços inspirados numa foto de referência do usuário, sem
# copiá-la): rosto alongado, cabelo grisalho penteado para trás, óculos redondos, nariz
# longo, meio sorriso, rugas, colarinho branco, gravata preta e smoking.
# Coordenadas (x centrado, y) com x medido na mesma escala de y.
HEAD_CENTER_Y = 0.38
HEAD_RX = 0.165
HEAD_RY = 0.31
EYE_U = 0.37  # olhos, em coordenadas da cabeça (u de -1 a 1, v de -1 topo a 1 queixo)
EYE_V = -0.08
GLASSES_RADIUS = 0.056  # raio das lentes, na escala de y
MOUTH_V = 0.6  # linha da boca no centro
SMILE_RISE = 0.11  # quanto os cantos da boca sobem
MOUTH_CLOSED_SIGMA = 0.02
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


def _plane(grid: GridSpec) -> tuple[Floats, Floats]:
    """Posição de cada célula: x centrado (na escala de y) e y de 0 (topo) a 1 (base)."""
    ys = (np.arange(grid.rows, dtype=np.float32) + 0.5) / grid.rows
    xs = (np.arange(grid.cols, dtype=np.float32) + 0.5) / grid.cols
    px = np.broadcast_to((xs[None, :] - 0.5) * grid.aspect, (grid.rows, grid.cols))
    py = np.broadcast_to(ys[:, None], (grid.rows, grid.cols))
    return px.astype(np.float32), py.astype(np.float32)


def _head_coords(grid: GridSpec) -> tuple[Floats, Floats]:
    """Coordenadas da cabeça para cada célula: u (-1 a 1 na largura) e v (-1 topo, 1 queixo)."""
    px, py = _plane(grid)
    v = ((py - HEAD_CENTER_Y) / HEAD_RY).astype(np.float32)
    # Rosto de idoso: maxilar estreito e queixo afinando na metade de baixo.
    taper = 1.0 - 0.32 * np.clip(v, 0.0, 1.0) ** 1.6
    u = (px / (HEAD_RX * taper)).astype(np.float32)
    return u, v


def _smile_v(u: AnyFloats) -> AnyFloats:
    """Linha da boca: meio sorriso, com o canto direito (de quem olha) um pouco mais alto."""
    return MOUTH_V - SMILE_RISE * (u / 0.32) ** 2 - 0.03 * u


def _line(px: AnyFloats, py: AnyFloats, a: tuple[float, float], b: tuple[float, float]) -> Floats:
    """Distância de cada célula ao segmento a–b (na escala de y)."""
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = np.clip(((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy), 0.0, 1.0)
    return np.asarray(np.hypot(px - (ax + t * dx), py - (ay + t * dy)), dtype=np.float32)


def _eye_centers() -> tuple[tuple[float, float], tuple[float, float]]:
    """Centros dos olhos (e das lentes), em (x centrado, y)."""
    y = HEAD_CENTER_Y + EYE_V * HEAD_RY
    return (-EYE_U * HEAD_RX, y), (EYE_U * HEAD_RX, y)


def _height_map(grid: GridSpec) -> Floats:
    """Relevo (z) da figura: cabeça com cabelo, orelhas e traços do rosto, pescoço e ombros."""
    u, v = _head_coords(grid)
    px, py = _plane(grid)
    q = 1.0 - u**2 - v**2
    inside = q > 0
    head = np.sqrt(np.clip(q, 0.0, None))
    au = np.abs(u)
    head = (
        head
        + (
            0.06 * _gauss(v + 0.78, 0.14)  # volume do cabelo no alto
            + 0.12 * _gauss(v + 0.24, 0.05) * _gauss(au - 0.4, 0.22)  # sobrancelhas grossas
            - 0.26 * _gauss(au - EYE_U, 0.13) * _gauss(v - EYE_V, 0.09)  # órbitas fundas
            + 0.3
            * _gauss(u, 0.08)
            * np.clip((v + 0.15) / 0.6, 0.0, 1.0)
            * (v < 0.42)  # nariz longo
            + 0.14 * _gauss(u, 0.13) * _gauss(v - 0.4, 0.06)  # ponta do nariz
            + 0.06 * _gauss(au - 0.5, 0.12) * _gauss(v - 0.18, 0.1)  # maçãs do rosto
            - 0.03 * _gauss(au - 0.6, 0.12) * _gauss(v - 0.42, 0.14)  # bochechas fundas
            + 0.06 * _gauss(u, 0.18) * _gauss(v - 0.88, 0.07)  # queixo
        )
        * inside
    )
    # Orelhas, para fora da cabeça na altura dos olhos.
    for side in (-1.0, 1.0):
        ex, ey = side * HEAD_RX * 1.0, HEAD_CENTER_Y + 0.02
        ear_q = 1.0 - ((px - ex) / 0.03) ** 2 - ((py - ey) / 0.075) ** 2
        head = np.maximum(head, np.sqrt(np.clip(ear_q, 0.0, None)) * 0.35)

    neck = np.sqrt(np.clip(1.0 - (px / 0.085) ** 2, 0.0, None)) * 0.5 * (py > 0.6)
    shoulders_q = 1.0 - (px / 0.6) ** 2 - ((py - 1.1) / 0.3) ** 2
    shoulders = np.sqrt(np.clip(shoulders_q, 0.0, None)) * 0.85
    return np.asarray(np.maximum(np.maximum(head, neck), shoulders), dtype=np.float32)


def _lighting(z: Floats) -> Floats:
    """Luz difusa vinda de cima, da esquerda e da frente."""
    dz_dy, dz_dx = np.gradient(z * 6.0)
    normal = np.stack([-dz_dx, -dz_dy, np.ones_like(z)])
    normal /= np.linalg.norm(normal, axis=0)
    light = np.array([-0.3, -0.3, 0.9], dtype=np.float32)
    light /= np.linalg.norm(light)
    diffuse = np.clip(np.tensordot(light, normal, axes=1), 0.0, 1.0)
    inside = np.clip(z * 4.0, 0.0, 1.0)  # borda suave da figura
    shade = (0.25 + 0.75 * diffuse**2.0) * inside
    return np.asarray(shade, dtype=np.float32)


def _details(grid: GridSpec, light: Floats) -> Floats:
    """Cor (claro/escuro) de cada parte e traços que o relevo sozinho não mostra."""
    u, v = _head_coords(grid)
    px, py = _plane(grid)
    au = np.abs(u)
    in_head = (u**2 + v**2) < 1.0

    # Cabelo grisalho penteado para trás: mais claro, com fios em sulcos.
    hairline = -0.52 + 0.32 * au**2
    hair = in_head & (v < hairline)
    strands = 0.9 + 0.1 * np.sin(u * 17.0 + v * 7.0)
    light = np.where(hair, np.minimum(1.0, light * 1.25 + 0.12) * strands, light)

    # Sombras fixas: olhos, sob o nariz, sulcos do sorriso e rugas da testa.
    shadow = (
        0.85 * _gauss(au - EYE_U, 0.1) * _gauss(v - EYE_V, 0.05)
        + 0.55 * _gauss(u, 0.2) * _gauss(v - 0.47, 0.035)
        + 0.35 * sum(_gauss(v - (-0.44 + 0.08 * k), 0.012) for k in range(3)) * (au < 0.55)
    )
    for side in (-1.0, 1.0):
        fold = _line(u, v, (side * 0.22, 0.4), (side * 0.38, 0.6))  # nariz até a boca
        shadow = shadow + 0.3 * _gauss(fold, 0.025)
    light = light * (1.0 - np.clip(shadow, 0.0, 0.95) * in_head)

    # Smoking: paletó escuro, camisa branca em V, colarinho e gravata preta.
    body = py > 0.66
    jacket = body & (np.abs(px) > 0.09)
    v_neck = (py - 0.66) * 0.55 + 0.05
    shirt = body & (np.abs(px) <= v_neck)
    lapel = body & (np.abs(np.abs(px) - v_neck) < 0.012)
    tie = body & (np.abs(px) < 0.018 + 0.01 * np.clip((py - 0.7) / 0.3, 0.0, 1.0)) & (py > 0.69)
    collar = (py > 0.64) & (py < 0.71) & (np.abs(px) < 0.09) & (np.abs(px) > 0.015)
    light = np.where(jacket, light * 0.38, light)
    light = np.where(shirt | collar, np.maximum(light, 0.55) * 1.15, light)
    light = np.where(lapel, np.maximum(light, 0.7), light)
    light = np.where(tie, light * 0.12, light)

    # Óculos redondos: aros, ponte e hastes acesos; lente um pouco mais escura.
    glasses = np.zeros_like(light)
    lens = np.zeros_like(light, dtype=bool)
    centers = _eye_centers()
    for cx, cy in centers:
        dist = np.hypot(px - cx, py - cy)
        glasses = np.maximum(glasses, _gauss(dist - GLASSES_RADIUS, 0.011))
        lens |= dist < GLASSES_RADIUS * 0.85
        ear_x = np.sign(cx) * HEAD_RX * 1.0
        temple = _line(px, py, (cx + np.sign(cx) * GLASSES_RADIUS, cy), (ear_x, cy + 0.01))
        glasses = np.maximum(glasses, 0.7 * _gauss(temple, 0.009))
    (lx, ly), (rx, ry) = centers
    bridge = _line(px, py, (lx + GLASSES_RADIUS, ly - 0.01), (rx - GLASSES_RADIUS, ry - 0.01))
    glasses = np.maximum(glasses, _gauss(bridge, 0.01))
    light = np.where(lens, light * 0.7, light)
    # Reflexo pequeno no alto de cada lente.
    for cx, cy in centers:
        glint = _gauss(np.hypot(px - (cx - 0.02), py - (cy - 0.022)), 0.01)
        light = np.maximum(light, 0.8 * glint)
    light = np.maximum(light, 0.95 * glasses)
    return np.asarray(np.clip(light, 0.0, None), dtype=np.float32)


@lru_cache(maxsize=2)
def _build(low_power: bool) -> Figure:
    grid = GRID_LOW_POWER if low_power else GRID_NORMAL
    z = _height_map(grid)
    light = _details(grid, _lighting(z))
    light /= max(float(light.max()), 1e-6)  # a parte mais iluminada chega a 1
    u, v = _head_coords(grid)

    rng = np.random.default_rng(0x4A41)  # semente fixa: o rosto é sempre o mesmo
    shape = (DROPS_PER_COLUMN, grid.cols)
    rows = grid.rows
    trail = rng.uniform(rows * 0.25, rows * 0.7, shape)
    return Figure(
        grid=grid,
        light=light.astype(np.float32),
        mouth_u=u,
        mouth_v=(v - _smile_v(u)).astype(np.float32),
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
    darkness = 0.55 + 0.35 * min(1.0, max(0.0, mouth_open))
    return (figure.light * (1.0 - darkness * mouth)).astype(np.float32)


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
) -> tuple[Floats, Floats, Floats]:
    """Brilho verde e branco dos glifos e brilho próprio da figura (0 a 1) de cada célula.

    O brilho próprio é desenhado suave, por baixo dos glifos: dá corpo ao rosto, que só com
    os traços finos dos glifos perde contraste.

    `wave`, se dada, é um ganho por coluna (onda de brilho do estado `thinking`).
    """
    light = face_light(figure, mouth_open)
    fade, heads = rain(figure, clock)
    background = figure.depth[None, :] * (BACKGROUND_GLOW + BACKGROUND_RAIN * fade)
    on_face = np.minimum(1.0, 1.15 * light**1.6 * (FACE_BASE + (1.0 - FACE_BASE) * fade))
    green = np.maximum(background, on_face)
    white = heads * (0.35 + 0.65 * np.maximum(light, figure.depth[None, :] * 0.6))
    # Realce quase branco nas partes mais iluminadas do rosto (testa, nariz, maçãs).
    highlight = np.clip((light - 0.62) / 0.38, 0.0, 1.0) * (0.3 + 0.45 * fade)
    white = np.maximum(white, highlight)
    glow = FACE_GLOW * light**1.6
    if wave is not None:
        green = green * wave[None, :]
        glow = glow * wave[None, :]
    return (
        np.clip(green, 0.0, 1.0).astype(np.float32),
        np.clip(white, 0.0, 1.0).astype(np.float32),
        np.clip(glow, 0.0, 1.0).astype(np.float32),
    )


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
    boxes = []
    for cx, cy in _eye_centers():
        x = 0.5 + cx / FACE_ASPECT
        boxes.append((x - 0.012, cy - 0.01, x + 0.012, cy + 0.01))
    return tuple(boxes)


def glasses_ring_box(side: int) -> tuple[float, float, float, float]:
    """Caixa normalizada no aro de baixo da lente (side -1 esquerda, 1 direita)."""
    cx, cy = _eye_centers()[0 if side < 0 else 1]
    x = 0.5 + cx / FACE_ASPECT
    y = cy + GLASSES_RADIUS
    return (x - 0.01, y - 0.006, x + 0.01, y + 0.006)
