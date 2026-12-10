import QtQuick

// Rosto em rede neural (desenho do usuário): neurônios e sinapses formam a cabeça, com olhos
// digitais e boca articulada. Só recebe estado e volume; não conhece motores nem voz.
//   faceState: "idle" (repouso), "listening" (escutando), "thinking" (pensando), "speaking" (falando)
//   amplitude: volume de 0 a 1 (a voz do Jarbas ao falar; a do microfone ao escutar)
Item {
    id: face

    property bool lowPower: false
    property string faceState: "idle"
    property real amplitude: 0.0

    // 60 quadros por segundo no modo normal; 30 no modo leve (spec: Desempenho).
    readonly property int frameIntervalMs: lowPower ? 33 : 16
    readonly property int nodeCount: canvas.nos.length
    readonly property int edgeCount: canvas.conexoes.length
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
        : "#00d4ff"
    property color neuralColor: stateColor
    Behavior on neuralColor { ColorAnimation { duration: 400 } }

    // Proporção do desenho original (500 x 460); o desenho se ajusta sem deformar.
    implicitWidth: 500
    implicitHeight: 460

    Timer {
        interval: face.frameIntervalMs
        repeat: true
        running: face.visible
        onTriggered: {
            // Pulso da rede: mais rápido enquanto pensa.
            var speed = face.shownState === "thinking" ? 4.0 : 1.6
            canvas.fasePulso += speed * interval / 1000
            canvas.requestPaint()
        }
    }

    Canvas {
        id: canvas
        anchors.fill: parent

        property real fasePulso: 0.0
        property int paintCount: 0

        // Nós (neurônios) que formam a estrutura do rosto, em coordenadas de 0 a 1.
        readonly property var nos: [
            // Contorno da cabeça
            {x: 0.50, y: 0.12}, {x: 0.30, y: 0.18}, {x: 0.70, y: 0.18},
            {x: 0.20, y: 0.35}, {x: 0.80, y: 0.35}, {x: 0.22, y: 0.58},
            {x: 0.78, y: 0.58}, {x: 0.34, y: 0.78}, {x: 0.66, y: 0.78},
            {x: 0.50, y: 0.86},
            // Testa / córtex
            {x: 0.40, y: 0.25}, {x: 0.60, y: 0.25}, {x: 0.50, y: 0.30},
            // Sobrancelhas
            {x: 0.28, y: 0.34}, {x: 0.42, y: 0.35},
            {x: 0.58, y: 0.35}, {x: 0.72, y: 0.34},
            // Nariz
            {x: 0.50, y: 0.44}, {x: 0.46, y: 0.55}, {x: 0.54, y: 0.55},
            // Bochechas
            {x: 0.30, y: 0.52}, {x: 0.70, y: 0.52}
        ]

        // Conexões (sinapses) entre os índices dos nós acima.
        readonly property var conexoes: [
            [0,1], [0,2], [1,3], [2,4], [3,5], [4,6], [5,7], [6,8], [7,9], [8,9],
            [0,10], [0,11], [1,10], [2,11], [10,12], [11,12], [10,11],
            [10,14], [11,15], [3,13], [4,16], [13,14], [15,16],
            [12,17], [14,17], [15,17], [17,18], [17,19], [18,19],
            [3,20], [5,20], [18,20], [4,21], [6,21], [19,21],
            [20,7], [21,8], [18,7], [19,8]
        ]

        function rgba(c, a) {
            return "rgba(" + Math.round(c.r * 255) + "," + Math.round(c.g * 255) + ","
                + Math.round(c.b * 255) + "," + a + ")"
        }

        onPaint: {
            var ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            paintCount += 1

            // Maior caixa com a proporção do desenho, centralizada; k é a escala dos tamanhos.
            var w = Math.min(width, height * 500 / 460)
            var h = w * 460 / 500
            var ox = (width - w) / 2
            var oy = (height - h) / 2
            var k = w / 500
            var cor = face.neuralColor
            var estado = face.shownState
            var ativo = estado !== "idle"

            // 1. Halo de energia atrás da cabeça (fica de fora no modo leve).
            if (!face.lowPower) {
                var grad = ctx.createRadialGradient(ox + w * 0.5, oy + h * 0.48, 20 * k,
                                                    ox + w * 0.5, oy + h * 0.48, 210 * k)
                grad.addColorStop(0, rgba(cor, 0.22 + 0.15 * face.smoothLevel))
                grad.addColorStop(1, rgba(cor, 0))
                ctx.fillStyle = grad
                ctx.fillRect(0, 0, width, height)
            }

            // 2. Conexões sinápticas, com brilho que pulsa.
            ctx.lineWidth = (ativo ? 2.0 : 1.2) * k
            for (var i = 0; i < conexoes.length; i++) {
                var a = nos[conexoes[i][0]]
                var b = nos[conexoes[i][1]]
                ctx.strokeStyle = rgba(cor, 0.35 + 0.25 * Math.sin(fasePulso + i))
                ctx.beginPath()
                ctx.moveTo(ox + a.x * w, oy + a.y * h)
                ctx.lineTo(ox + b.x * w, oy + b.y * h)
                ctx.stroke()
            }

            // 3. Nós neurais: núcleo branco e halo na cor do estado.
            for (var j = 0; j < nos.length; j++) {
                var n = nos[j]
                var raio = 3.2 + Math.sin(fasePulso * 1.5 + j) * 1.2
                if (ativo) raio += face.smoothLevel * 2.5
                raio *= k
                ctx.fillStyle = "#ffffff"
                ctx.beginPath()
                ctx.arc(ox + n.x * w, oy + n.y * h, raio * 0.5, 0, Math.PI * 2)
                ctx.fill()
                ctx.fillStyle = rgba(cor, 0.7)
                ctx.beginPath()
                ctx.arc(ox + n.x * w, oy + n.y * h, raio, 0, Math.PI * 2)
                ctx.fill()
            }

            // 4. Olhos digitais.
            desenharOlho(ctx, ox + w * 0.36, oy + h * 0.42, k, cor)
            desenharOlho(ctx, ox + w * 0.64, oy + h * 0.42, k, cor)

            // 5. Boca articulada: abre conforme o volume.
            var bocaX = ox + w * 0.50
            var bocaY = oy + h * 0.67
            var larguraBoca = (68 + face.mouthLevel * 14) * k
            var aberturaBoca = (4 + face.mouthLevel * 36) * k
            ctx.strokeStyle = rgba(cor, 1)
            ctx.lineWidth = 3 * k
            ctx.fillStyle = rgba(cor, 0.25)
            ctx.beginPath()
            ctx.moveTo(bocaX - larguraBoca / 2, bocaY)
            ctx.quadraticCurveTo(bocaX, bocaY - aberturaBoca * 0.6, bocaX + larguraBoca / 2, bocaY)
            ctx.quadraticCurveTo(bocaX, bocaY + aberturaBoca, bocaX - larguraBoca / 2, bocaY)
            ctx.closePath()
            ctx.fill()
            ctx.stroke()

            // Linha de frequência vocal enquanto fala ou escuta.
            if (estado === "speaking" || estado === "listening") {
                ctx.strokeStyle = "#ffffff"
                ctx.lineWidth = 1.5 * k
                ctx.beginPath()
                ctx.moveTo(bocaX - larguraBoca * 0.35, bocaY)
                ctx.lineTo(bocaX + larguraBoca * 0.35, bocaY)
                ctx.stroke()
            }
        }

        function desenharOlho(ctx, cx, cy, k, cor) {
            // Ao escutar, o anel do olho se abre e acompanha a voz de quem fala.
            var pulsoOlho = face.shownState === "listening" ? 4 + 6 * face.smoothLevel : 0
            ctx.strokeStyle = rgba(cor, 1)
            ctx.lineWidth = 2.5 * k
            ctx.beginPath()
            ctx.arc(cx, cy, (18 + pulsoOlho) * k, 0, Math.PI * 2)
            ctx.stroke()

            ctx.fillStyle = rgba(cor, 1)
            ctx.beginPath()
            ctx.arc(cx, cy, (7 + face.smoothLevel * 4) * k, 0, Math.PI * 2)
            ctx.fill()

            ctx.fillStyle = "#ffffff"
            ctx.beginPath()
            ctx.arc(cx, cy, 3 * k, 0, Math.PI * 2)
            ctx.fill()
        }
    }
}
