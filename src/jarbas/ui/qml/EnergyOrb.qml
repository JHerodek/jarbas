import QtQuick

// Rosto do Jarbas: esfera de energia feita de partículas, com núcleo brilhante, anéis em órbita
// e um anel de voz no centro que muda de forma com cada som da fala. Só recebe estado, volume,
// formato de boca e modo leve; não conhece motores nem voz.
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
    readonly property int particleCount: lowPower ? 260 : 520
    readonly property alias paintCount: canvas.paintCount

    // Estado desconhecido aparece como repouso, sem erro.
    readonly property var knownStates: ["idle", "listening", "thinking", "speaking"]
    readonly property string shownState: knownStates.indexOf(faceState) >= 0 ? faceState : "idle"

    // Volume limitado a 0..1 (NaN vira 0), suavizado para não pular de um quadro ao outro.
    readonly property real level: isNaN(amplitude) ? 0 : Math.max(0, Math.min(1, amplitude))
    property real smoothLevel: shownState === "speaking" || shownState === "listening" ? level : 0
    Behavior on smoothLevel { NumberAnimation { duration: 90 } }

    // Formato do anel de voz para cada som: abertura (0 a 1) e largura relativa.
    readonly property var visemeShapes: ({
        "rest": [0.06, 1.0], "open": [1.0, 1.0], "wide": [0.42, 1.35], "round": [0.75, 0.6],
        "closed": [0.0, 1.08], "teeth": [0.2, 1.15], "narrow": [0.3, 0.9]
    })
    readonly property bool hasViseme: shownState === "speaking" && visemeShapes[viseme] !== undefined
    // Abertura do anel (0 a 1): ao falar segue o som (ou só o volume, sem fonemas);
    // ao escutar, abre pouco; parado nos outros estados.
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
            // Giro da esfera: rápido ao pensar, um pouco mais vivo ao falar.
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
        // Pontos da esfera (espiral de Fibonacci: espalhados por igual), recalculados só quando
        // o número de partículas muda.
        property var pontos: esfera(orb.particleCount)

        function esfera(n) {
            var out = []
            var ouro = Math.PI * (3 - Math.sqrt(5))
            for (var i = 0; i < n; i++) {
                var y = 1 - (i + 0.5) / n * 2
                var r = Math.sqrt(1 - y * y)
                var a = ouro * i
                out.push([Math.cos(a) * r, y, Math.sin(a) * r])
            }
            return out
        }

        function rgba(c, a) {
            return "rgba(" + Math.round(c.r * 255) + "," + Math.round(c.g * 255) + ","
                + Math.round(c.b * 255) + "," + a + ")"
        }

        // Anel em órbita: elipse inclinada que gira; `frente` desenha só a metade da frente.
        function orbita(ctx, cx, cy, raio, incl, fase, cor, alfa, frente) {
            ctx.beginPath()
            var primeiro = true
            for (var i = 0; i <= 72; i++) {
                var t = i / 72 * Math.PI * 2
                var x = Math.cos(t), z = Math.sin(t)
                var y = z * Math.sin(incl)
                z = z * Math.cos(incl)
                var xr = x * Math.cos(fase) - y * Math.sin(fase)
                var yr = x * Math.sin(fase) + y * Math.cos(fase)
                if ((z > 0) !== frente) { primeiro = true; continue }
                if (primeiro) { ctx.moveTo(cx + xr * raio, cy + yr * raio); primeiro = false }
                else ctx.lineTo(cx + xr * raio, cy + yr * raio)
            }
            ctx.strokeStyle = rgba(cor, alfa)
            ctx.stroke()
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
            var R = Math.min(width, height) * 0.3
            var t = tempo
            var i

            // 1. Halo de energia atrás da esfera (fica de fora no modo leve).
            if (!leve) {
                var halo = ctx.createRadialGradient(cx, cy, R * 0.2, cx, cy, R * 1.9)
                halo.addColorStop(0, rgba(cor, (0.28 + 0.25 * nivel).toFixed(3)))
                halo.addColorStop(0.55, rgba(cor, 0.06))
                halo.addColorStop(1, rgba(cor, 0))
                ctx.fillStyle = halo
                ctx.fillRect(0, 0, width, height)
            }

            // 2. Metade de trás dos anéis em órbita.
            var orbitas = [[1.38, 1.15, giro * 0.7], [1.52, 1.35, -giro * 0.5 + 1.2],
                           [1.25, 0.9, giro * 1.1 + 2.4]]
            ctx.lineWidth = Math.max(0.8, R / 140)
            for (i = 0; i < orbitas.length; i++)
                orbita(ctx, cx, cy, R * orbitas[i][0], orbitas[i][1], orbitas[i][2], cor, 0.12, false)

            // 3. Núcleo: pulsa devagar e cresce com a voz.
            var pulso = 0.5 + 0.5 * Math.sin(t * (estado === "thinking" ? 5 : 1.6))
            var rn = R * (0.5 + 0.08 * pulso + 0.3 * nivel)
            var nucleo = ctx.createRadialGradient(cx, cy, 0, cx, cy, rn)
            nucleo.addColorStop(0, "rgba(255,255,255,0.95)")
            nucleo.addColorStop(0.25, rgba(cor, 0.75))
            nucleo.addColorStop(1, rgba(cor, 0))
            ctx.fillStyle = nucleo
            ctx.beginPath()
            ctx.arc(cx, cy, rn, 0, Math.PI * 2)
            ctx.fill()

            // Malha da esfera: meridianos e paralelos que giram junto, mais fortes na frente.
            var cosG0 = Math.cos(giro), sinG0 = Math.sin(giro)
            var cI = Math.cos(0.35), sI = Math.sin(0.35)
            function projeta(px, py, pz) {
                var x = px * cosG0 + pz * sinG0
                var z = -px * sinG0 + pz * cosG0
                return [x, py * cI - z * sI, py * sI + z * cI]
            }
            for (var frente = 0; frente < 2; frente++) {
                ctx.beginPath()
                for (var mer = 0; mer < 8; mer++) {
                    var lon = mer / 8 * Math.PI
                    var aberto = false
                    for (var s = 0; s <= 48; s++) {
                        var lat = s / 48 * Math.PI * 2
                        var q = projeta(Math.cos(lon) * Math.cos(lat), Math.sin(lat), Math.sin(lon) * Math.cos(lat))
                        if ((q[2] > 0) !== (frente === 1)) { aberto = false; continue }
                        if (!aberto) { ctx.moveTo(cx + q[0] * R, cy - q[1] * R); aberto = true }
                        else ctx.lineTo(cx + q[0] * R, cy - q[1] * R)
                    }
                }
                for (var par = 1; par < 6; par++) {
                    var la = -Math.PI / 2 + par / 6 * Math.PI
                    aberto = false
                    for (s = 0; s <= 48; s++) {
                        var lo = s / 48 * Math.PI * 2
                        q = projeta(Math.cos(la) * Math.cos(lo), Math.sin(la), Math.cos(la) * Math.sin(lo))
                        if ((q[2] > 0) !== (frente === 1)) { aberto = false; continue }
                        if (!aberto) { ctx.moveTo(cx + q[0] * R, cy - q[1] * R); aberto = true }
                        else ctx.lineTo(cx + q[0] * R, cy - q[1] * R)
                    }
                }
                ctx.lineWidth = Math.max(0.6, R / 200)
                ctx.strokeStyle = rgba(cor, frente === 1 ? 0.22 : 0.08)
                ctx.stroke()
            }

            // 4. Partículas da esfera: giram, ondulam com a energia e brilham mais na frente.
            var cosG = Math.cos(giro), sinG = Math.sin(giro)
            var incl = 0.35, cosI = Math.cos(incl), sinI = Math.sin(incl)
            var onda = estado === "thinking" ? 0.07 : 0.035
            var voz = estado === "listening" ? -0.10 * nivel : 0.16 * nivel
            var camadas = [[], [], []]
            for (i = 0; i < pontos.length; i++) {
                var p = pontos[i]
                var x = p[0] * cosG + p[2] * sinG
                var z = -p[0] * sinG + p[2] * cosG
                var y = p[1] * cosI - z * sinI
                z = p[1] * sinI + z * cosI
                // Ondulação: duas ondas que percorrem a superfície; a voz empurra para fora
                // (ou puxa para dentro, ao escutar).
                var d = onda * Math.sin(3 * p[1] * Math.PI + t * 2.2) * Math.cos(2 * Math.atan2(p[2], p[0]) - t * 1.3)
                    + voz * (0.5 + 0.5 * Math.sin(6 * p[1] + t * 9))
                var r = R * (1 + d)
                camadas[z < -0.3 ? 0 : z < 0.35 ? 1 : 2].push([cx + x * r, cy - y * r])
            }
            var tamanhos = [0.55, 0.85, 1.25]
            var alfas = [0.25, 0.55, 0.95]
            var base = Math.max(0.8, R / 95)
            for (var c = 0; c < 3; c++) {
                var lista = camadas[c]
                var tam = base * tamanhos[c] * (1 + 0.35 * nivel)
                if (!leve && c === 2) {
                    // Brilho em volta das partículas da frente.
                    ctx.beginPath()
                    for (i = 0; i < lista.length; i++) {
                        ctx.moveTo(lista[i][0] + tam * 3, lista[i][1])
                        ctx.arc(lista[i][0], lista[i][1], tam * 3, 0, Math.PI * 2)
                    }
                    ctx.fillStyle = rgba(cor, 0.12)
                    ctx.fill()
                }
                ctx.beginPath()
                for (i = 0; i < lista.length; i++) {
                    ctx.moveTo(lista[i][0] + tam, lista[i][1])
                    ctx.arc(lista[i][0], lista[i][1], tam, 0, Math.PI * 2)
                }
                ctx.fillStyle = c === 2 ? "rgba(255,255,255," + alfas[c] + ")" : rgba(cor, alfas[c])
                ctx.fill()
            }

            // 5. Metade da frente dos anéis, com uma faísca correndo em cada um.
            ctx.lineWidth = Math.max(0.8, R / 120)
            for (i = 0; i < orbitas.length; i++)
                orbita(ctx, cx, cy, R * orbitas[i][0], orbitas[i][1], orbitas[i][2], cor, 0.35, true)
            ctx.fillStyle = "rgba(255,255,255,0.9)"
            for (i = 0; i < orbitas.length; i++) {
                var ta = t * (estado === "thinking" ? 2.4 : 0.9) * (i % 2 ? -1 : 1) + i * 2.1
                var ox = Math.cos(ta), oz = Math.sin(ta)
                var oy = oz * Math.sin(orbitas[i][1])
                if (oz * Math.cos(orbitas[i][1]) <= 0) continue
                var f = orbitas[i][2], rr = R * orbitas[i][0]
                ctx.beginPath()
                ctx.arc(cx + (ox * Math.cos(f) - oy * Math.sin(f)) * rr,
                        cy + (ox * Math.sin(f) + oy * Math.cos(f)) * rr, base * 1.8, 0, Math.PI * 2)
                ctx.fill()
            }

            // 6. Anel de voz no centro.
            anelDeVoz(ctx, cx, cy, R, cor, estado, nivel, leve)
        }

        // O anel de voz muda de forma com cada som ao falar (abre em A, arredonda em O e U,
        // estica em E e I, fecha em M, B e P); ao escutar, vira uma onda que segue o microfone;
        // em repouso e pensando, é uma linha fina que respira.
        function anelDeVoz(ctx, cx, cy, R, cor, estado, nivel, leve) {
            var largura = R * 0.42 * orb.ringWidth
            var abertura = R * (0.025 + 0.34 * orb.ringOpen)
            var pontosAnel = []
            var n = 64
            for (var i = 0; i <= n; i++) {
                var a = i / n * Math.PI * 2
                var x = Math.cos(a), y = Math.sin(a)
                var px = cx + x * largura
                // Lábio de baixo abre um pouco mais que o de cima.
                var py = cy - y * abertura * (y > 0 ? 0.8 : 1.15)
                if (estado === "listening") {
                    var onda = Math.sin(x * 9 + tempo * 14) * R * 0.09 * nivel * (1 - x * x)
                    py += onda * (y > 0 ? 1 : -1) * 0.5 + Math.sin(x * 5 - tempo * 6) * R * 0.02 * nivel
                } else if (estado !== "speaking") {
                    py -= y * R * 0.01 * Math.sin(tempo * 1.8)
                }
                pontosAnel.push([px, py])
            }
            var passadas = leve ? [[2.2, 0.9]] : [[9, 0.12], [4.5, 0.3], [2.2, 0.9]]
            for (var k = 0; k < passadas.length; k++) {
                ctx.beginPath()
                ctx.moveTo(pontosAnel[0][0], pontosAnel[0][1])
                for (i = 1; i < pontosAnel.length; i++) ctx.lineTo(pontosAnel[i][0], pontosAnel[i][1])
                ctx.closePath()
                ctx.lineWidth = passadas[k][0] * Math.max(0.6, R / 140)
                ctx.strokeStyle = k === passadas.length - 1 ? "rgba(255,255,255,0.95)"
                    : rgba(cor, passadas[k][1])
                ctx.stroke()
            }
            if (orb.ringOpen > 0.05) {
                ctx.fillStyle = rgba(cor, (0.15 + 0.3 * orb.ringOpen).toFixed(3))
                ctx.beginPath()
                ctx.moveTo(pontosAnel[0][0], pontosAnel[0][1])
                for (i = 1; i < pontosAnel.length; i++) ctx.lineTo(pontosAnel[i][0], pontosAnel[i][1])
                ctx.closePath()
                ctx.fill()
            }
        }
    }
}
