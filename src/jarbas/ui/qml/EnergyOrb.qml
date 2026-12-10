import QtQuick

// Rosto do Jarbas: esfera de energia fluida (contorno que ondula, correntes de luz por dentro e
// núcleo brilhante) com uma linha de voz no centro: difusa e larga nas bordas, forte e fina no
// meio, que ondula com cada som da fala. Só recebe estado, volume, formato de boca e modo leve;
// não conhece motores nem voz.
//   faceState: "idle" (repouso), "listening" (escutando), "thinking" (pensando), "speaking" (falando)
//   amplitude: volume de 0 a 1 (a voz do Jarbas ao falar; a do microfone ao escutar)
//   viseme: formato de boca do fonema que soa (voice/visemes.py); vazio quando não há fonemas
Item {
    id: orb

    property bool lowPower: false
    property string faceState: "idle"
    property real amplitude: 0.0
    property string viseme: ""

    // 60 quadros por segundo no modo normal; 30 no modo leve (spec: Desempenho).
    readonly property int frameIntervalMs: lowPower ? 33 : 16
    // Correntes de luz dentro da esfera.
    readonly property int bandCount: lowPower ? 4 : 8
    readonly property alias paintCount: canvas.paintCount

    // Estado desconhecido aparece como repouso, sem erro.
    readonly property var knownStates: ["idle", "listening", "thinking", "speaking"]
    readonly property string shownState: knownStates.indexOf(faceState) >= 0 ? faceState : "idle"

    // Volume limitado a 0..1 (NaN vira 0), suavizado para não pular de um quadro ao outro.
    readonly property real level: isNaN(amplitude) ? 0 : Math.max(0, Math.min(1, amplitude))
    property real smoothLevel: shownState === "speaking" || shownState === "listening" ? level : 0
    Behavior on smoothLevel { NumberAnimation { duration: 90 } }

    // Formato da linha de voz para cada som: abertura da onda (0 a 1) e comprimento relativo.
    readonly property var visemeShapes: ({
        "rest": [0.06, 1.0], "open": [1.0, 1.0], "wide": [0.42, 1.35], "round": [0.75, 0.6],
        "closed": [0.0, 1.08], "teeth": [0.2, 1.15], "narrow": [0.3, 0.9]
    })
    readonly property bool hasViseme: shownState === "speaking" && visemeShapes[viseme] !== undefined
    // Abertura da linha de voz (0 a 1): ao falar segue o som (ou só o volume, sem fonemas);
    // ao escutar, abre pouco; parada nos outros estados.
    readonly property real mouthLevel: shownState === "speaking"
        ? (hasViseme ? visemeShapes[viseme][0] * (0.6 + 0.4 * smoothLevel) : smoothLevel)
        : shownState === "listening" ? 0.25 * smoothLevel : 0
    readonly property real mouthWidth: hasViseme ? visemeShapes[viseme][1] : 1.0
    property real ringOpen: mouthLevel
    property real ringWidth: mouthWidth
    Behavior on ringOpen { NumberAnimation { duration: 70; easing.type: Easing.OutQuad } }
    Behavior on ringWidth { NumberAnimation { duration: 70; easing.type: Easing.OutQuad } }

    // Uma cor por estado, com transição suave.
    readonly property color stateColor: shownState === "listening" ? "#00ff88"
        : shownState === "speaking" ? "#ff2d95"
        : shownState === "thinking" ? "#a855f7"
        : "#00e5ff"
    property color neuralColor: stateColor
    Behavior on neuralColor { ColorAnimation { duration: 400 } }

    implicitWidth: 460
    implicitHeight: 460

    Timer {
        interval: orb.frameIntervalMs
        repeat: true
        running: orb.visible
        onTriggered: {
            var dt = interval / 1000
            canvas.tempo += dt
            // Velocidade das correntes: rápida ao pensar, mais viva ao falar.
            var giro = orb.shownState === "thinking" ? 1.6
                : orb.shownState === "speaking" ? 0.55 : orb.shownState === "listening" ? 0.4 : 0.25
            canvas.giro += giro * dt
            canvas.requestPaint()
        }
    }

    Canvas {
        id: canvas
        anchors.fill: parent
        renderStrategy: Canvas.Threaded

        property real tempo: 0.0
        property real giro: 0.0
        property int paintCount: 0

        function rgba(c, a) {
            return "rgba(" + Math.round(c.r * 255) + "," + Math.round(c.g * 255) + ","
                + Math.round(c.b * 255) + "," + a + ")"
        }

        // Contorno da esfera: um círculo que só ondula de leve com a voz, como um líquido.
        function contorno(ctx, cx, cy, R, nivel) {
            var t = tempo
            var agita = 0.004 + 0.022 * nivel
            ctx.beginPath()
            for (var i = 0; i <= 96; i++) {
                var a = i / 96 * Math.PI * 2
                var r = R * (1 + agita * (Math.sin(3 * a + t * 1.3) * 0.6
                    + Math.sin(5 * a - t * 1.7 + 1.1) * 0.3 + Math.sin(2 * a + t * 0.7 + 2.3) * 0.4))
                var x = cx + Math.cos(a) * r, y = cy + Math.sin(a) * r
                if (i === 0) ctx.moveTo(x, y)
                else ctx.lineTo(x, y)
            }
            ctx.closePath()
        }

        onPaint: {
            var ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            paintCount += 1

            var cor = orb.neuralColor
            var estado = orb.shownState
            var nivel = orb.smoothLevel
            var leve = orb.lowPower
            var cx = width / 2, cy = height / 2
            var R = Math.min(width, height) * 0.34
            var i

            // 1. Halo de energia atrás da esfera (fica de fora no modo leve).
            if (!leve) {
                var halo = ctx.createRadialGradient(cx, cy, R * 0.6, cx, cy, R * 1.8)
                halo.addColorStop(0, rgba(cor, (0.22 + 0.2 * nivel).toFixed(3)))
                halo.addColorStop(1, rgba(cor, 0))
                ctx.fillStyle = halo
                ctx.fillRect(0, 0, width, height)
            }

            // 2. Corpo da esfera: luz vinda de cima à esquerda, cor plena no meio e quase escuro
            // na borda, para dar volume.
            var lx = cx - R * 0.35, ly = cy - R * 0.4
            contorno(ctx, cx, cy, R, nivel)
            var corpo = ctx.createRadialGradient(lx, ly, R * 0.05, cx, cy, R * 1.02)
            corpo.addColorStop(0, rgba(cor, 0.75))
            corpo.addColorStop(0.5, rgba(cor, 0.38))
            corpo.addColorStop(0.85, rgba(cor, 0.14))
            corpo.addColorStop(1, rgba(cor, 0.06))
            ctx.fillStyle = corpo
            ctx.fill()

            // 3. Correntes de luz: faixas largas e suaves que fluem por dentro da esfera.
            ctx.save()
            contorno(ctx, cx, cy, R, nivel)
            ctx.clip()
            ctx.globalCompositeOperation = "lighter"
            var n = orb.bandCount
            for (var b = 0; b < n; b++) {
                var fase = giro * (1 + b * 0.17) + b * 1.9
                var base = -0.85 + 1.7 * (b + 0.5) / n
                var amp = 0.18 + 0.12 * Math.sin(b * 2.3) + 0.25 * nivel
                ctx.beginPath()
                for (i = 0; i <= 40; i++) {
                    var u = -1.1 + 2.2 * i / 40
                    var v = base + amp * Math.sin(u * 2.4 + fase) * Math.cos(u * 1.1 - fase * 0.6)
                    // Curvatura da esfera: as correntes se curvam como paralelos de um globo.
                    var curva = Math.sqrt(Math.max(0, 1 - u * u * 0.8))
                    var px = cx + u * R, py = cy + v * R * curva + R * 0.12 * (1 - curva)
                    if (i === 0) ctx.moveTo(px, py)
                    else ctx.lineTo(px, py)
                }
                var largura = R * (0.10 + 0.08 * Math.sin(fase * 0.8 + b))
                var passadas = leve ? [[1.0, 0.10]] : [[1.6, 0.05], [0.8, 0.08], [0.25, 0.14]]
                for (var k = 0; k < passadas.length; k++) {
                    ctx.lineWidth = Math.max(1, largura * passadas[k][0])
                    ctx.strokeStyle = rgba(cor, passadas[k][1])
                    ctx.stroke()
                }
            }
            // Núcleo: luz branca no meio, que pulsa e cresce com a voz.
            var pulso = 0.5 + 0.5 * Math.sin(tempo * (estado === "thinking" ? 5 : 1.6))
            var rn = R * (0.45 + 0.08 * pulso + 0.3 * nivel)
            var nucleo = ctx.createRadialGradient(cx, cy, 0, cx, cy, rn)
            nucleo.addColorStop(0, "rgba(255,255,255,0.55)")
            nucleo.addColorStop(0.35, rgba(cor, 0.35))
            nucleo.addColorStop(1, rgba(cor, 0))
            ctx.fillStyle = nucleo
            ctx.fillRect(cx - rn, cy - rn, rn * 2, rn * 2)
            // Sombra: escurece a borda por cima das correntes, para a esfera ter volume.
            var sombra = ctx.createRadialGradient(lx, ly, R * 0.3, cx, cy, R * 1.05)
            sombra.addColorStop(0, "rgba(0,0,0,0)")
            sombra.addColorStop(0.7, "rgba(0,0,0,0.15)")
            sombra.addColorStop(1, "rgba(0,0,0,0.6)")
            ctx.globalCompositeOperation = "source-over"
            ctx.fillStyle = sombra
            ctx.fillRect(cx - R * 1.2, cy - R * 1.2, R * 2.4, R * 2.4)
            // Brilho de borda suave (sem linha): luz que atravessa a superfície perto da borda.
            ctx.globalCompositeOperation = "lighter"
            var aro = ctx.createRadialGradient(cx, cy, R * 0.78, cx, cy, R * 1.02)
            aro.addColorStop(0, rgba(cor, 0))
            aro.addColorStop(0.8, rgba(cor, 0.16))
            aro.addColorStop(1, rgba(cor, 0))
            ctx.fillStyle = aro
            ctx.fillRect(cx - R * 1.2, cy - R * 1.2, R * 2.4, R * 2.4)
            // Reflexo da luz em cima à esquerda.
            var reflexo = ctx.createRadialGradient(lx, ly, 0, lx, ly, R * 0.45)
            reflexo.addColorStop(0, "rgba(255,255,255,0.35)")
            reflexo.addColorStop(1, "rgba(255,255,255,0)")
            ctx.fillStyle = reflexo
            ctx.fillRect(lx - R * 0.5, ly - R * 0.5, R, R)
            ctx.restore()

            // 5. Linha de voz no centro.
            linhaDeVoz(ctx, cx, cy, R, cor, estado, nivel, leve)
        }

        // Linha de voz: difusa e larga nas bordas, fina e forte no meio. Ao falar, ondula no
        // meio conforme cada som (alta em A, curta em O e U, longa em E e I, reta em M, B e P);
        // ao escutar, segue o microfone; em repouso e pensando, respira devagar.
        function linhaDeVoz(ctx, cx, cy, R, cor, estado, nivel, leve) {
            var L = R * 1.0 * Math.min(1.2, orb.ringWidth)
            var onda = R * (0.01 + 0.30 * orb.ringOpen)
            var freq = estado === "listening" ? 9 : 6
            var vel = estado === "listening" ? 14 : estado === "speaking" ? 18 : 2
            var passos = 80
            // Centro da linha em cada ponto: a onda é mais alta no meio e some nas pontas.
            var meio = []
            for (var i = 0; i <= passos; i++) {
                var u = -1 + 2 * i / passos
                var env = Math.pow(1 - u * u, 1.6)
                var y = Math.sin(u * freq + tempo * vel) * onda * env
                if (estado !== "speaking" && estado !== "listening")
                    y += Math.sin(u * 3 + tempo * 1.5) * R * 0.012 * env
                meio.push([cx + u * L, cy + y, Math.abs(u)])
            }
            // Camadas da mais larga e difusa à mais fina e forte: a espessura cresce para as
            // bordas (expoente) e a luz fica concentrada no meio (gradiente horizontal).
            ctx.save()
            ctx.globalCompositeOperation = "lighter"
            var camadas = leve
                ? [[0.16, 0.014, 0.35], [0.0, 0.007, 1.0]]
                : [[0.34, 0.03, 0.20], [0.20, 0.018, 0.32], [0.09, 0.009, 0.6], [0.0, 0.005, 1.0]]
            for (var c = 0; c < camadas.length; c++) {
                var borda = R * camadas[c][0], centro = R * camadas[c][1] + 0.6
                ctx.beginPath()
                for (i = 0; i <= passos; i++) {
                    var h = centro + (borda - centro) * Math.pow(meio[i][2], 1.4)
                    if (i === 0) ctx.moveTo(meio[i][0], meio[i][1] - h)
                    else ctx.lineTo(meio[i][0], meio[i][1] - h)
                }
                for (i = passos; i >= 0; i--) {
                    h = centro + (borda - centro) * Math.pow(meio[i][2], 1.4)
                    ctx.lineTo(meio[i][0], meio[i][1] + h)
                }
                ctx.closePath()
                var grad = ctx.createLinearGradient(cx - L, cy, cx + L, cy)
                var forte = camadas[c][2]
                var ultima = c === camadas.length - 1
                grad.addColorStop(0, rgba(cor, 0))
                grad.addColorStop(0.12, rgba(cor, (forte * 0.45).toFixed(3)))
                grad.addColorStop(0.5, ultima ? "rgba(255,255,255," + forte + ")" : rgba(cor, forte))
                grad.addColorStop(0.88, rgba(cor, (forte * 0.45).toFixed(3)))
                grad.addColorStop(1, rgba(cor, 0))
                ctx.fillStyle = grad
                ctx.fill()
            }
            ctx.restore()
        }
    }
}
