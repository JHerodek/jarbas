.pragma library

// Malha do rosto em rede neural (receita do usuário): pontos no contorno, olhos, sobrancelhas,
// nariz e boca, mais nós internos sorteados dentro da elipse do rosto; nós próximos se ligam
// como sinapses. A semente é fixa, então o rosto é o mesmo em toda execução.
// Coordenadas em unidades do desenho: x de -4.2 a 4.2, y de -5.2 a 5.2 (y para cima).

var KIND_CONTOUR = 0
var KIND_EYE = 1
var KIND_PUPIL = 2
var KIND_BROW = 3
var KIND_NOSE = 4
var KIND_MOUTH_CENTER = 5
var KIND_UPPER_LIP = 6
var KIND_LOWER_LIP = 7
var KIND_INNER = 8

var EYE_Y = 0.95
var EYE_X = 1.35
var MOUTH_Y = -1.85
var MAX_LINK = 0.92
var ALPHA_LEVELS = 8

// Gerador pseudoaleatório com semente (mulberry32): mesmo resultado em qualquer máquina.
function seeded(seed) {
    var state = seed >>> 0
    return function () {
        state = (state + 0x6D2B79F5) >>> 0
        var t = state
        t = Math.imul(t ^ (t >>> 15), t | 1)
        t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296
    }
}

function linspace(a, b, n, endpoint) {
    var out = []
    var steps = endpoint === false ? n : n - 1
    for (var i = 0; i < n; i++)
        out.push(a + (b - a) * (steps === 0 ? 0 : i / steps))
    return out
}

function build() {
    var xs = [], ys = [], kinds = [], sides = []
    function add(x, y, kind, side) {
        xs.push(x); ys.push(y); kinds.push(kind); sides.push(side || 0)
    }
    var i, t

    // 1. Contorno do rosto: oval que afina no queixo.
    var tc = linspace(0, 2 * Math.PI, 90, false)
    for (i = 0; i < tc.length; i++) {
        t = tc[i]
        var chin = Math.sin(t) < 0 ? 0.85 : 1.0
        add(3.2 * Math.cos(t), 4.3 * Math.sin(t) * chin, KIND_CONTOUR)
    }

    // 2. Olhos: contorno e pupila.
    for (var side = -1; side <= 1; side += 2) {
        var cx = side * EYE_X
        var te = linspace(0, 2 * Math.PI, 22, false)
        for (i = 0; i < te.length; i++)
            add(cx + 0.65 * Math.cos(te[i]), EYE_Y + 0.28 * Math.sin(te[i]), KIND_EYE, side)
        add(cx, EYE_Y, KIND_PUPIL, side)
    }

    // 3. Sobrancelhas.
    for (side = -1; side <= 1; side += 2) {
        var bx = linspace(side * 0.65, side * 2.05, 10)
        var arc = linspace(0, Math.PI, 10)
        for (i = 0; i < 10; i++)
            add(bx[i], 1.55 + 0.15 * Math.sin(arc[i]), KIND_BROW, side)
    }

    // 4. Nariz: ponte e base.
    var bridge = linspace(0.85, -0.65, 8)
    for (i = 0; i < bridge.length; i++)
        add(0.0, bridge[i], KIND_NOSE)
    var base = linspace(-0.45, 0.45, 7)
    for (i = 0; i < base.length; i++)
        add(base[i], -0.75 - 0.1 * Math.cos(base[i] * 3), KIND_NOSE)

    // 5. Boca: linha central (sorriso leve) e lábios de cima e de baixo.
    var upper = [], lower = []
    var mx = linspace(-1.1, 1.1, 18)
    for (i = 0; i < mx.length; i++) {
        var x = mx[i]
        var yc = MOUTH_Y + 0.12 * x * x
        add(x, yc, KIND_MOUTH_CENTER)
        upper.push(xs.length)
        add(x, yc + 0.22 * Math.cos(x * 1.3), KIND_UPPER_LIP)
        lower.push(xs.length)
        add(x, yc - 0.25 * Math.cos(x * 1.3), KIND_LOWER_LIP)
    }

    // 6. Nós internos: a malha neural que preenche o rosto.
    var rnd = seeded(42)
    var cand = []
    for (i = 0; i < 350; i++) cand.push(-2.8 + 5.6 * rnd())
    for (i = 0; i < 350; i++) {
        var px = cand[i], py = -3.8 + 7.6 * rnd()
        var f = py < 0 ? 0.85 : 1.0
        if ((px / 2.9) * (px / 2.9) + (py / (3.9 * f)) * (py / (3.9 * f)) < 0.92)
            add(px, py, KIND_INNER)
    }

    // Sinapses: nós mais próximos que MAX_LINK; quanto mais perto, mais forte a linha.
    var ea = [], eb = [], level = []
    var n = xs.length
    for (i = 0; i < n; i++) {
        for (var j = i + 1; j < n; j++) {
            var dx = xs[i] - xs[j], dy = ys[i] - ys[j]
            var d = Math.sqrt(dx * dx + dy * dy)
            if (d < MAX_LINK) {
                var strength = 1 - d / MAX_LINK
                ea.push(i); eb.push(j)
                level.push(Math.min(ALPHA_LEVELS - 1, Math.floor(strength * ALPHA_LEVELS)))
            }
        }
    }

    // Mesmas sinapses agrupadas por intensidade, para desenhar cada grupo de uma vez.
    var groups = []
    for (var g = 0; g < ALPHA_LEVELS; g++) groups.push([])
    for (i = 0; i < ea.length; i++) groups[level[i]].push(i)

    return {
        xs: xs, ys: ys, kinds: kinds, sides: sides, groups: groups,
        ea: ea, eb: eb, level: level, upper: upper, lower: lower
    }
}

var mesh = build()
