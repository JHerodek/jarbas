.pragma library

// Malha do rosto em rede neural. As linhas do rosto viram neurônios em sequência:
// contorno da cabeça (têmporas, maçãs, mandíbula e queixo), orelhas, pescoço e ombros,
// olhos amendoados com íris e pálpebra, sobrancelhas, nariz, lábios, maçãs do rosto e sulcos.
// Nós internos espalhados preenchem o rosto, e cada nó se liga aos vizinhos mais próximos
// (sinapses). A semente é fixa, então o rosto é o mesmo em toda execução.
// Coordenadas em unidades do desenho: x de -4.2 a 4.2, y de -6.7 a 4.7 (y para cima).

var KIND_CONTOUR = 0
var KIND_EYE = 1
var KIND_PUPIL = 2
var KIND_BROW = 3
var KIND_NOSE = 4
var KIND_MOUTH_CENTER = 5
var KIND_UPPER_LIP = 6
var KIND_LOWER_LIP = 7
var KIND_INNER = 8
var KIND_BODY = 9

var EYE_Y = 0.95
var EYE_X = 1.3
var MOUTH_Y = -1.85
var CHIN_Y = -3.95
var TOP = 4.7
var BOTTOM = -6.7
var WIDTH = 8.4
var MAX_LINK = 0.9
var NEIGHBOURS = 5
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

// Curva suave (Catmull-Rom) pelos pontos de controle, com um nó a cada `step` unidades.
function smooth(points, step) {
    var out = []
    for (var i = 0; i < points.length - 1; i++) {
        var p0 = points[Math.max(0, i - 1)], p1 = points[i]
        var p2 = points[i + 1], p3 = points[Math.min(points.length - 1, i + 2)]
        var len = Math.sqrt((p2[0] - p1[0]) * (p2[0] - p1[0]) + (p2[1] - p1[1]) * (p2[1] - p1[1]))
        var n = Math.max(1, Math.round(len / step))
        for (var s = 0; s < n; s++) {
            var t = s / n, t2 = t * t, t3 = t2 * t
            var c = [0, 0]
            for (var d = 0; d < 2; d++) {
                c[d] = 0.5 * (2 * p1[d] + (-p0[d] + p2[d]) * t
                    + (2 * p0[d] - 5 * p1[d] + 4 * p2[d] - p3[d]) * t2
                    + (-p0[d] + 3 * p1[d] - 3 * p2[d] + p3[d]) * t3)
            }
            out.push(c)
        }
    }
    out.push(points[points.length - 1])
    return out
}

function mirror(points) {
    var out = []
    for (var i = 0; i < points.length; i++) out.push([-points[i][0], points[i][1]])
    return out
}

// Metade direita do contorno da cabeça, do alto ao queixo.
var HEAD_RIGHT = [
    [0, 4.35], [1.25, 4.15], [2.2, 3.6], [2.75, 2.75], [2.95, 1.8], [2.92, 1.0],
    [2.98, 0.2], [2.85, -0.8], [2.6, -1.75], [2.2, -2.65], [1.6, -3.35], [0.85, -3.82], [0, CHIN_Y]
]

// Meia largura da cabeça na altura y (interpolação do contorno).
function halfWidthAt(y) {
    for (var i = 0; i < HEAD_RIGHT.length - 1; i++) {
        var a = HEAD_RIGHT[i], b = HEAD_RIGHT[i + 1]
        if (y <= a[1] && y >= b[1]) {
            var t = (a[1] - y) / (a[1] - b[1])
            return a[0] + (b[0] - a[0]) * t
        }
    }
    return 0
}

function build() {
    var xs = [], ys = [], kinds = [], sides = []
    var curves = []
    function add(x, y, kind, side) {
        xs.push(x); ys.push(y); kinds.push(kind); sides.push(side || 0)
        return xs.length - 1
    }
    // Uma linha do rosto: os nós entram em sequência e são ligados um ao outro.
    function line(points, kind, side, closed) {
        var ids = []
        for (var i = 0; i < points.length; i++) ids.push(add(points[i][0], points[i][1], kind, side))
        if (closed) ids.push(ids[0])
        curves.push(ids)
        return ids
    }
    var i, side, t, x, u

    // 1. Contorno da cabeça: têmporas, maçãs, mandíbula e queixo.
    var head = smooth(mirror(HEAD_RIGHT).reverse().concat(HEAD_RIGHT.slice(1)), 0.24)
    line(head.slice(0, head.length - 1), KIND_CONTOUR, 0, true)

    for (side = -1; side <= 1; side += 2) {
        // 2. Orelhas.
        line(smooth([[side * 2.95, 1.25], [side * 3.4, 1.35], [side * 3.55, 0.7],
                     [side * 3.4, -0.2], [side * 3.1, -0.7], [side * 2.9, -0.6]], 0.2), KIND_CONTOUR, side)
        line(smooth([[side * 3.08, 0.9], [side * 3.3, 0.5], [side * 3.18, -0.1]], 0.2), KIND_CONTOUR, side)

        // 3. Pescoço e ombros (ficam parados quando a boca abre).
        line(smooth([[side * 1.55, -3.25], [side * 1.65, -4.3], [side * 1.85, -5.1],
                     [side * 2.9, -5.6], [side * 3.7, -6.0], [side * 4.1, -6.6]], 0.26), KIND_BODY, side)

        // 4. Olho amendoado: pálpebras de cima e de baixo, íris, pupila e dobra da pálpebra.
        var cx = side * EYE_X
        var lid = []
        for (i = 0; i <= 12; i++) {
            t = -1 + i / 6
            lid.push([cx + 0.62 * t, EYE_Y + 0.27 * Math.pow(1 - t * t, 0.7)])
        }
        for (i = 11; i >= 1; i--) {
            t = -1 + i / 6
            lid.push([cx + 0.62 * t, EYE_Y - 0.2 * Math.pow(1 - t * t, 0.7)])
        }
        line(lid, KIND_EYE, side, true)
        var iris = []
        for (i = 0; i < 10; i++) {
            iris.push([cx + 0.17 * Math.cos(i / 10 * 2 * Math.PI),
                       EYE_Y + 0.17 * Math.sin(i / 10 * 2 * Math.PI)])
        }
        line(iris, KIND_EYE, side, true)
        add(cx, EYE_Y, KIND_PUPIL, side)
        line(smooth([[cx - side * 0.55, EYE_Y + 0.32], [cx, EYE_Y + 0.45],
                     [cx + side * 0.6, EYE_Y + 0.3]], 0.2), KIND_EYE, side)

        // 5. Sobrancelha: duas fileiras que afinam para fora.
        line(smooth([[side * 0.55, 1.6], [side * 1.2, 1.82], [side * 1.85, 1.78], [side * 2.2, 1.55]], 0.2),
             KIND_BROW, side)
        line(smooth([[side * 0.6, 1.47], [side * 1.25, 1.66], [side * 1.85, 1.62]], 0.22), KIND_BROW, side)

        // 6. Maçã do rosto e sulco do nariz até o canto da boca.
        line(smooth([[side * 1.45, -0.15], [side * 1.95, 0.05], [side * 2.45, 0.42]], 0.26), KIND_CONTOUR, side)
        line(smooth([[side * 0.78, -0.82], [side * 1.08, -1.3], [side * 1.25, -1.75]], 0.22), KIND_CONTOUR, side)

        // 7. Nariz: lateral da ponte e asa com narina.
        line(smooth([[side * 0.2, 0.75], [side * 0.24, 0.0], [side * 0.4, -0.45]], 0.22), KIND_NOSE, side)
        line(smooth([[side * 0.4, -0.45], [side * 0.55, -0.6], [side * 0.42, -0.78],
                     [side * 0.18, -0.74]], 0.14), KIND_NOSE, side)
    }
    // Ponta do nariz.
    line(smooth([[-0.18, -0.74], [0, -0.68], [0.18, -0.74]], 0.12), KIND_NOSE)

    // 8. Boca: lábio de cima com o arco do cupido, linha central e lábio de baixo.
    var upper = []
    for (i = 0; i <= 16; i++) {
        x = -1.05 + 2.1 * i / 16
        u = x / 1.05
        upper.push(add(x, MOUTH_Y + 0.08 * u * u + 0.26 * Math.pow(1 - u * u, 0.6)
                       - 0.08 * Math.exp(-(x * x) / 0.03), KIND_UPPER_LIP))
    }
    curves.push(upper)
    var middle = [upper[0]], lower = [upper[0]]
    for (i = 1; i < 16; i++) {
        x = -1.05 + 2.1 * i / 16
        u = x / 1.05
        middle.push(add(x, MOUTH_Y + 0.08 * u * u, KIND_MOUTH_CENTER))
    }
    for (i = 1; i < 16; i++) {
        x = -1.05 + 2.1 * i / 16
        u = x / 1.05
        lower.push(add(x, MOUTH_Y + 0.08 * u * u - 0.3 * Math.pow(1 - u * u, 0.7), KIND_LOWER_LIP))
    }
    middle.push(upper[16])
    lower.push(upper[16])
    curves.push(middle)
    curves.push(lower)

    // 9. Dobra do queixo e linha do cabelo.
    line(smooth([[-0.55, -2.75], [0, -2.85], [0.55, -2.75]], 0.2), KIND_CONTOUR)
    line(smooth([[-2.5, 2.9], [-1.4, 3.3], [0, 3.4], [1.4, 3.3], [2.5, 2.9]], 0.3), KIND_CONTOUR)

    // 10. Nós internos espalhados, sem amontoar: dentro da cabeça, no pescoço e nos ombros.
    var rnd = seeded(42)
    function farFromAll(px, py, minDist) {
        for (var k = 0; k < xs.length; k++) {
            var dx = xs[k] - px, dy = ys[k] - py
            if (dx * dx + dy * dy < minDist * minDist) return false
        }
        return true
    }
    var px, py
    for (i = 0; i < 1400; i++) {
        px = -3.0 + 6.0 * rnd()
        py = CHIN_Y + (4.35 - CHIN_Y) * rnd()
        if (Math.abs(px) < halfWidthAt(py) - 0.15 && farFromAll(px, py, 0.36))
            add(px, py, KIND_INNER)
    }
    for (i = 0; i < 500; i++) {
        px = -4.1 + 8.2 * rnd()
        py = -3.5 - 3.1 * rnd()
        var halfBody = py > -5.1 ? 1.6 : 1.85 + (-5.1 - py) * 1.7
        if (Math.abs(px) < halfBody - 0.1 && farFromAll(px, py, 0.5)) add(px, py, KIND_BODY)
    }

    // Sinapses: as linhas do rosto, mais cada nó com seus vizinhos mais próximos.
    var seen = {}
    var ea = [], eb = [], level = []
    function link(a, b, strength) {
        if (a === b) return
        var key = a < b ? a + "_" + b : b + "_" + a
        if (seen[key]) return
        seen[key] = true
        ea.push(a); eb.push(b)
        level.push(Math.max(0, Math.min(ALPHA_LEVELS - 1, Math.floor(strength * ALPHA_LEVELS))))
    }
    for (var c = 0; c < curves.length; c++)
        for (i = 1; i < curves[c].length; i++) link(curves[c][i - 1], curves[c][i], 1)
    var n = xs.length
    for (i = 0; i < n; i++) {
        var near = []
        for (var j = 0; j < n; j++) {
            if (j === i) continue
            var dx = xs[i] - xs[j], dy = ys[i] - ys[j]
            var d = Math.sqrt(dx * dx + dy * dy)
            if (d < MAX_LINK) near.push([d, j])
        }
        near.sort(function (p, q) { return p[0] - q[0] })
        for (var m = 0; m < Math.min(NEIGHBOURS, near.length); m++)
            link(i, near[m][1], 1 - near[m][0] / MAX_LINK)
    }

    // Mesmas sinapses agrupadas por intensidade, para desenhar cada grupo de uma vez.
    var groups = []
    for (var g = 0; g < ALPHA_LEVELS; g++) groups.push([])
    for (i = 0; i < ea.length; i++) groups[level[i]].push(i)

    return {
        xs: xs, ys: ys, kinds: kinds, sides: sides, groups: groups, curves: curves,
        ea: ea, eb: eb, level: level, upper: upper, lower: lower
    }
}

var mesh = build()
