import QtQuick
import "faceMesh.js" as FaceMesh

// Rosto em rede neural: as linhas de uma cabeça (contorno, orelhas, pescoço, olhos, nariz e boca)
// e nós internos, ligados aos vizinhos mais próximos como sinapses (faceMesh.js).
// Só recebe estado e volume; não conhece motores nem voz.
//   faceState: "idle" (repouso), "listening" (escutando), "thinking" (pensando), "speaking" (falando)
//   amplitude: volume de 0 a 1 (a voz do Jarbas ao falar; a do microfone ao escutar)
Item {
    id: face

    property bool lowPower: false
    property string faceState: "idle"
    property real amplitude: 0.0

    // 60 quadros por segundo no modo normal; 30 no modo leve (spec: Desempenho).
    readonly property int frameIntervalMs: lowPower ? 33 : 16
    readonly property int nodeCount: FaceMesh.mesh.xs.length
    readonly property int edgeCount: FaceMesh.mesh.ea.length
    readonly property alias paintCount: canvas.paintCount

    // Estado desconhecido aparece como repouso, sem erro.
    readonly property var knownStates: ["idle", "listening", "thinking", "speaking"]
    readonly property string shownState: knownStates.indexOf(faceState) >= 0 ? faceState : "idle"

    // Volume limitado a 0..1 (NaN vira 0), suavizado para não pular de um quadro ao outro.
    readonly property real level: isNaN(amplitude) ? 0 : Math.max(0, Math.min(1, amplitude))
    property real smoothLevel: shownState === "speaking" || shownState === "listening" ? level : 0
    Behavior on smoothLevel { NumberAnimation { duration: 90 } }
    // Abertura da boca (0 a 1): acompanha a fala; ao escutar, mexe só um pouco.
    readonly property real mouthLevel: shownState === "speaking" ? smoothLevel
        : shownState === "listening" ? 0.25 * smoothLevel : 0

    // Uma cor por estado, com transição suave.
    readonly property color stateColor: shownState === "listening" ? "#00ff88"
        : shownState === "speaking" ? "#ff007f"
        : shownState === "thinking" ? "#a855f7"
        : "#00f0ff"
    property color neuralColor: stateColor
    Behavior on neuralColor { ColorAnimation { duration: 400 } }

    // Proporção do desenho (8.4 x 11.4 unidades); o desenho se ajusta sem deformar.
    implicitWidth: 420
    implicitHeight: 570

    Timer {
        interval: face.frameIntervalMs
        repeat: true
        running: face.visible
        onTriggered: {
            var dt = interval / 1000
            canvas.tempo += dt
            // Onda que percorre a rede: mais rápida enquanto pensa.
            var speed = face.shownState === "thinking" ? 2.6 : face.shownState === "idle" ? 1.0 : 1.8
            canvas.fase += speed * dt
            canvas.requestPaint()
        }
    }

    Canvas {
        id: canvas
        anchors.fill: parent
        renderStrategy: Canvas.Threaded

        property real tempo: 0.0
        property real fase: 0.0
        property int paintCount: 0
        // Posições do quadro atual (a malha deformada pela boca, olhos e sobrancelhas).
        property var px: []
        property var py: []

        function rgba(c, a) {
            return "rgba(" + Math.round(c.r * 255) + "," + Math.round(c.g * 255) + ","
                + Math.round(c.b * 255) + "," + a + ")"
        }

        // Piscar: a cada 4,5 s, os olhos fecham e abrem em 0,18 s (não pisca ao escutar).
        function blink() {
            if (face.shownState === "listening") return 1.0
            var p = tempo % 4.5
            return p < 0.18 ? Math.max(0.08, Math.abs(Math.cos(p / 0.18 * Math.PI))) : 1.0
        }

        // Move os nós da boca, do queixo, dos olhos e das sobrancelhas conforme o estado.
        function deform() {
            var m = FaceMesh.mesh
            var n = m.xs.length
            var open = face.mouthLevel
            var listening = face.shownState === "listening"
            var thinking = face.shownState === "thinking"
            var eyeScale = listening ? 1.0 + 0.3 * face.smoothLevel : 1.0
            var eyeOpen = blink() * eyeScale
            for (var i = 0; i < n; i++) {
                var x = m.xs[i], y = m.ys[i], kind = m.kinds[i]
                // Cantos da boca ficam no lugar; o centro abre mais.
                var taper = Math.max(0, Math.cos(x / 1.25 * Math.PI / 2))
                if (kind === FaceMesh.KIND_LOWER_LIP) y -= 0.62 * open * taper
                else if (kind === FaceMesh.KIND_MOUTH_CENTER) y -= 0.30 * open * taper
                else if (kind === FaceMesh.KIND_UPPER_LIP) y += 0.12 * open * taper
                else if (kind === FaceMesh.KIND_EYE) {
                    var cx = m.sides[i] * FaceMesh.EYE_X
                    x = cx + (x - cx) * eyeScale
                    y = FaceMesh.EYE_Y + (y - FaceMesh.EYE_Y) * eyeOpen
                } else if (kind === FaceMesh.KIND_BROW) {
                    // Sobe ao escutar; a ponta de dentro desce um pouco ao pensar.
                    if (listening) y += 0.18 * face.smoothLevel + 0.06
                    if (thinking) y -= 0.10 * Math.max(0, 1 - (Math.abs(x) - 0.65) / 1.4)
                } else if (kind !== FaceMesh.KIND_BODY && y < FaceMesh.MOUTH_Y - 0.3) {
                    // Queixo acompanha a boca aberta.
                    y -= 0.30 * open * Math.max(0, 1 - Math.abs(x) / 3.2)
                }
                px[i] = x
                py[i] = y
            }
        }

        // Onda de brilho: sai do centro em repouso, do "cérebro" ao pensar, da boca ao falar,
        // e entra no rosto ao escutar. Devolve [origem x, origem y, raio, intensidade].
        function wave() {
            var r = (fase * 2.2) % 7.0
            switch (face.shownState) {
            case "thinking": return [0, 2.6, (fase * 2.4) % 5.5, 0.9]
            case "speaking": return [0, FaceMesh.MOUTH_Y, r, 0.35 + 0.65 * face.smoothLevel]
            case "listening": return [0, 0.5, 7.0 - r, 0.4 + 0.6 * face.smoothLevel]
            default: return [0, 0.5, r, 0.45]
            }
        }

        onPaint: {
            var ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            paintCount += 1

            var m = FaceMesh.mesh
            deform()

            // Maior caixa com a proporção do desenho, centralizada; s = pixels por unidade.
            var alto = FaceMesh.TOP - FaceMesh.BOTTOM
            var w = Math.min(width, height * FaceMesh.WIDTH / alto)
            var s = w / FaceMesh.WIDTH
            var cx = width / 2
            // cy é a posição na tela do y = 0 do desenho.
            var cy = height / 2 + (FaceMesh.TOP + FaceMesh.BOTTOM) / 2 * s
            var k = w / 420
            var cor = face.neuralColor
            var i, a, b

            // 1. Halo de energia atrás da cabeça (fica de fora no modo leve).
            if (!face.lowPower) {
                var grad = ctx.createRadialGradient(cx, cy, 0.3 * s, cx, cy, 5.2 * s)
                grad.addColorStop(0, rgba(cor, 0.16 + 0.14 * face.smoothLevel))
                grad.addColorStop(1, rgba(cor, 0))
                ctx.fillStyle = grad
                ctx.fillRect(0, 0, width, height)
            }

            // 2. Sinapses, agrupadas por intensidade (um traço por grupo).
            ctx.lineWidth = Math.max(0.6, 0.9 * k)
            for (var lv = 0; lv < FaceMesh.ALPHA_LEVELS; lv++) {
                var group = m.groups[lv]
                ctx.beginPath()
                for (var e = 0; e < group.length; e++) {
                    a = m.ea[group[e]]; b = m.eb[group[e]]
                    ctx.moveTo(cx + px[a] * s, cy - py[a] * s)
                    ctx.lineTo(cx + px[b] * s, cy - py[b] * s)
                }
                ctx.strokeStyle = rgba(cor, ((lv + 0.5) / FaceMesh.ALPHA_LEVELS * 0.65).toFixed(3))
                ctx.stroke()
            }

            // Linhas do rosto, mais fortes que a malha: dão a forma da cabeça e dos traços.
            ctx.beginPath()
            for (i = 0; i < m.curves.length; i++) {
                var curva = m.curves[i]
                ctx.moveTo(cx + px[curva[0]] * s, cy - py[curva[0]] * s)
                for (var c = 1; c < curva.length; c++)
                    ctx.lineTo(cx + px[curva[c]] * s, cy - py[curva[c]] * s)
            }
            ctx.lineWidth = Math.max(0.9, 1.5 * k)
            ctx.strokeStyle = rgba(cor, 0.85)
            ctx.stroke()

            // 3. Onda de brilho percorrendo as sinapses.
            var wv = wave()
            ctx.beginPath()
            for (i = 0; i < m.ea.length; i++) {
                a = m.ea[i]; b = m.eb[i]
                var mx = (px[a] + px[b]) / 2 - wv[0]
                var my = (py[a] + py[b]) / 2 - wv[1]
                if (Math.abs(Math.sqrt(mx * mx + my * my) - wv[2]) < 0.3) {
                    ctx.moveTo(cx + px[a] * s, cy - py[a] * s)
                    ctx.lineTo(cx + px[b] * s, cy - py[b] * s)
                }
            }
            ctx.lineWidth = Math.max(0.8, 1.3 * k)
            ctx.strokeStyle = rgba(cor, (0.8 * wv[3]).toFixed(3))
            ctx.stroke()

            // 4. Interior da boca: brilha quando ela abre.
            if (face.mouthLevel > 0.02) {
                ctx.beginPath()
                for (i = 0; i < m.upper.length; i++) {
                    a = m.upper[i]
                    if (i === 0) ctx.moveTo(cx + px[a] * s, cy - py[a] * s)
                    else ctx.lineTo(cx + px[a] * s, cy - py[a] * s)
                }
                for (i = m.lower.length - 1; i >= 0; i--) {
                    a = m.lower[i]
                    ctx.lineTo(cx + px[a] * s, cy - py[a] * s)
                }
                ctx.closePath()
                ctx.fillStyle = rgba(cor, (0.12 + 0.35 * face.mouthLevel).toFixed(3))
                ctx.fill()
            }

            // 5. Neurônios: brilho externo e núcleo branco.
            var glow = 0.075 * s * (1 + 0.3 * face.smoothLevel)
            ctx.beginPath()
            for (i = 0; i < px.length; i++) {
                ctx.moveTo(cx + px[i] * s + glow, cy - py[i] * s)
                ctx.arc(cx + px[i] * s, cy - py[i] * s, glow, 0, Math.PI * 2)
            }
            ctx.fillStyle = rgba(cor, 0.2)
            ctx.fill()

            var core = Math.max(0.9, 0.028 * s)
            ctx.beginPath()
            for (i = 0; i < px.length; i++) {
                ctx.moveTo(cx + px[i] * s + core, cy - py[i] * s)
                ctx.arc(cx + px[i] * s, cy - py[i] * s, core, 0, Math.PI * 2)
            }
            ctx.fillStyle = "#ffffff"
            ctx.fill()

            // 6. Pupilas: núcleo maior, que cresce com a voz.
            var pupil = (0.13 + 0.07 * face.smoothLevel) * s * blink()
            for (i = 0; i < px.length; i++) {
                if (m.kinds[i] !== FaceMesh.KIND_PUPIL) continue
                ctx.beginPath()
                ctx.arc(cx + px[i] * s, cy - py[i] * s, pupil * 1.8, 0, Math.PI * 2)
                ctx.fillStyle = rgba(cor, 0.25)
                ctx.fill()
                ctx.beginPath()
                ctx.arc(cx + px[i] * s, cy - py[i] * s, pupil, 0, Math.PI * 2)
                ctx.fillStyle = rgba(cor, 1)
                ctx.fill()
                ctx.beginPath()
                ctx.arc(cx + px[i] * s, cy - py[i] * s, pupil * 0.4, 0, Math.PI * 2)
                ctx.fillStyle = "#ffffff"
                ctx.fill()
            }
        }
    }
}
