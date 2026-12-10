"""Item Qt que desenha o rosto feito de chuva de código.

A cada quadro, `matrix.frame` dá o brilho de cada célula; aqui os glifos de um atlas
(pré-renderizado em alta resolução e reduzido, para ficarem nítidos) são compostos com numpy
numa imagem só, colorida em verde com cabeças quase brancas. A imagem é desenhada uma vez
nítida e duas vezes reduzida e somada por cima (brilho difuso, como o "bloom" do filme).
São poucas chamadas ao QPainter por quadro, com milhares de glifos.

O item recebe estado e amplitude e avança a animação com `advance(dt)`, chamado pela tela a
cada quadro. Não conhece motores nem voz.
"""

import logging

import numpy as np
from PySide6.QtCore import Property, QRectF, Qt, Signal, Slot
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtQml import QmlElement
from PySide6.QtQuick import QQuickPaintedItem

from jarbas.ui.face.animation import (
    clamp_amplitude,
    idle_pulse,
    is_valid_state,
    mouth_opening,
    rain_speed,
    ramp_towards,
    thinking_wave,
)
from jarbas.ui.face.matrix import (
    FACE_ASPECT,
    GLYPHS,
    MIRRORED,
    Figure,
    GridSpec,
    build_figure,
    frame,
    glyph_indices,
)

log = logging.getLogger(__name__)

QML_IMPORT_NAME = "Jarbas.Face"
QML_IMPORT_MAJOR_VERSION = 1
QML_IMPORT_MINOR_VERSION = 0

FONT_FAMILIES = ["MS Gothic", "Yu Gothic", "Meiryo", "IPAGothic", "Courier New", "monospace"]
ATLAS_OVERSAMPLE = 4
# Cor do rastro (verde Matrix) e da cabeça das gotas: pesos de 0 a 256 de cada canal RGB.
GREEN_RGB = (20, 256, 77)
WHITE_RGB = (217, 256, 224)
BLOOM = ((4, 0.55), (12, 0.45))  # (redução, opacidade) de cada camada de brilho difuso


def _fit_face(width: float, height: float) -> tuple[float, float, float, float]:
    """Maior retângulo com a proporção do rosto, centralizado: (x, y, largura, altura)."""
    face_w = min(width, height * FACE_ASPECT)
    face_h = face_w / FACE_ASPECT
    return ((width - face_w) / 2, (height - face_h) / 2, face_w, face_h)


def _make_atlas(grid: GridSpec) -> np.ndarray:
    """Máscaras (0 a 1) de cada glifo no tamanho da célula: forma (glifos, altura, largura).

    Cada glifo é desenhado `ATLAS_OVERSAMPLE` vezes maior e reduzido com suavização.
    """
    big_w, big_h = grid.cell_w * ATLAS_OVERSAMPLE, grid.cell_h * ATLAS_OVERSAMPLE
    image = QImage(big_w * len(GLYPHS), big_h, QImage.Format.Format_Grayscale8)
    image.fill(0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    font = QFont()
    font.setFamilies(FONT_FAMILIES)
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setPixelSize(round(big_h * 0.92))
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(QColor(255, 255, 255))
    for index, glyph in enumerate(GLYPHS):
        cell = QRectF(index * big_w, 0, big_w, big_h)
        painter.save()
        if index in MIRRORED:
            painter.translate(cell.center())
            painter.scale(-1, 1)
            painter.translate(-cell.center())
        painter.drawText(cell, Qt.AlignmentFlag.AlignCenter, glyph)
        painter.restore()
    painter.end()
    small = image.scaled(
        grid.cell_w * len(GLYPHS),
        grid.cell_h,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    stride = small.bytesPerLine()
    raw = np.frombuffer(small.constBits(), dtype=np.uint8, count=stride * grid.cell_h)
    pixels = raw.reshape(grid.cell_h, stride)[:, : grid.cell_w * len(GLYPHS)]
    masks = pixels.reshape(grid.cell_h, len(GLYPHS), grid.cell_w).transpose(1, 0, 2)
    boosted = (masks.astype(np.float32) / 255.0) ** 0.8
    return np.round(boosted * 255.0).astype(np.uint8)


def compose(
    atlas: np.ndarray, glyphs: np.ndarray, green: np.ndarray, white: np.ndarray
) -> np.ndarray:
    """Imagem RGB (uint8) do quadro: cada célula é o glifo dela, tingido pelo brilho dela.

    Tudo em inteiros: em ponto flutuante a composição levava ~10 ms por quadro.
    """
    rows, cols = glyphs.shape
    _count, cell_h, cell_w = atlas.shape
    # (rows, cell_h, cols, cell_w): já na ordem das linhas de pixels da imagem.
    masks = np.ascontiguousarray(atlas[glyphs].transpose(0, 2, 1, 3)).astype(np.uint32)
    g_level = np.round(green * 255.0).astype(np.uint32)[:, None, :, None]
    w_level = np.round(white * 255.0).astype(np.uint32)[:, None, :, None]
    g = (masks * g_level) >> 8
    w = (masks * w_level) >> 8
    out = np.empty((rows * cell_h, cols * cell_w, 3), dtype=np.uint8)
    for channel, (gk, wk) in enumerate(zip(GREEN_RGB, WHITE_RGB, strict=True)):
        value = (g * gk + w * wk) >> 8
        out[:, :, channel] = np.minimum(value, 255).reshape(rows * cell_h, cols * cell_w)
    return out


@QmlElement
class NeuralFaceItem(QQuickPaintedItem):
    lowPowerChanged = Signal()
    columnCountChanged = Signal()
    faceStateChanged = Signal()
    amplitudeChanged = Signal()

    def __init__(self, parent: QQuickPaintedItem | None = None) -> None:
        super().__init__(parent)
        self._low_power = False
        self._figure: Figure = build_figure(low_power=False)
        self._face_state = "idle"
        self._amplitude = 0.0
        self._time = 0.0
        self._rain_clock = 0.0
        self._thinking_weight = 0.0
        self._speaking_weight = 0.0
        self._atlases: dict[bool, np.ndarray] = {}
        # Mantêm viva a memória das imagens do último quadro (a QImage não copia os dados).
        self._pixels: np.ndarray | None = None
        self._backing: np.ndarray | None = None
        self._glow_image = QImage()
        self.setAntialiasing(True)

    # --- propriedades ----------------------------------------------------

    def _get_low_power(self) -> bool:
        return self._low_power

    def _set_low_power(self, value: bool) -> None:
        if value == self._low_power:
            return
        self._low_power = value
        self._figure = build_figure(low_power=value)
        self.lowPowerChanged.emit()
        self.columnCountChanged.emit()
        self.update()

    lowPower = Property(bool, _get_low_power, _set_low_power, notify=lowPowerChanged)

    def _get_column_count(self) -> int:
        return self._figure.grid.cols

    columnCount = Property(int, _get_column_count, notify=columnCountChanged)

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
        # O relógio da chuva acelera enquanto pensa, sem salto ao mudar de estado.
        self._rain_clock += dt * rain_speed(self._thinking_weight)
        self.update()

    def rain_clock(self) -> float:
        """Relógio da chuva (segundos, já com a aceleração do estado `thinking`)."""
        return self._rain_clock

    def mouth_gap(self) -> float:
        """Abertura atual da boca, de 0 (fechada) a 1 (amplitude máxima)."""
        return mouth_opening(self._amplitude * self._speaking_weight)

    # --- desenho ----------------------------------------------------------

    def _atlas(self) -> np.ndarray:
        if self._low_power not in self._atlases:
            self._atlases[self._low_power] = _make_atlas(self._figure.grid)
        return self._atlases[self._low_power]

    def frame_image(self) -> QImage:
        """Imagem do quadro atual, no tamanho interno da grade (sem brilho difuso)."""
        figure = self._figure
        cols = figure.grid.cols
        # Pulso lento no ocioso; onda horizontal de brilho enquanto pensa.
        gain = 0.9 + 0.1 * idle_pulse(self._time)
        xs = (np.arange(cols, dtype=np.float32) + 0.5) / cols
        wave = np.full(cols, gain, dtype=np.float32)
        if self._thinking_weight > 0.0:
            ripple = np.array([thinking_wave(float(x), self._time) for x in xs], dtype=np.float32)
            wave = wave * (1.0 + 0.5 * self._thinking_weight * ripple)
        green, white, glow = frame(figure, self._rain_clock, mouth_open=self.mouth_gap(), wave=wave)
        pixels = compose(self._atlas(), glyph_indices(figure, self._rain_clock), green, white)
        backing = np.ascontiguousarray(
            np.round(glow[:, :, None] * np.array(GREEN_RGB) * (255 / 256)).astype(np.uint8)
        )
        self._pixels = pixels
        self._backing = backing
        height, width, _ = pixels.shape
        self._glow_image = QImage(
            backing.data,
            backing.shape[1],
            backing.shape[0],
            backing.shape[1] * 3,
            QImage.Format.Format_RGB888,
        )
        return QImage(pixels.data, width, height, width * 3, QImage.Format.Format_RGB888)

    def paint(self, painter: QPainter) -> None:
        width, height = self.width(), self.height()
        if width <= 0 or height <= 0:
            return
        x, y, w, h = _fit_face(width, height)
        target = QRectF(x, y, w, h)
        image = self.frame_image()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        # Brilho próprio da figura (uma célula por pixel, ampliado suave) e os glifos por cima.
        painter.fillRect(target, QColor(0, 0, 0))
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        painter.drawImage(target, self._glow_image)
        painter.drawImage(target, image)
        # Brilho difuso: a imagem reduzida e ampliada de volta, somada por cima.
        for factor, opacity in BLOOM:
            small = image.scaled(
                max(1, image.width() // factor),
                max(1, image.height() // factor),
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            painter.setOpacity(opacity)
            painter.drawImage(target, small)
        painter.setOpacity(1.0)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)

    def boundingRect(self) -> QRectF:
        return QRectF(0, 0, self.width(), self.height())
