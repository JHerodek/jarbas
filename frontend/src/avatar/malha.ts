/**
 * Malha wireframe de uma cabeça humana low-poly, de frente, com pescoço e ombros.
 * Pura: sem DOM, testável no Node.
 *
 * Os pontos vêm da imagem de referência (`docs/design/referencia-avatar.png`), medidos em pixels
 * de um recorte ampliado 2x dessa imagem. O eixo do rosto fica em x = EIXO; cada ponto do lado
 * esquerdo (sufixo L) é espelhado no direito (sufixo R). As arestas finas vêm de uma triangulação
 * de Delaunay dos pontos; as linhas fortes (olhos, sobrancelhas, nariz, boca, contorno) são listadas à mão.
 */

export interface Vertice {
  x: number;
  y: number;
  z: number;
  /** Vértices que descem com o maxilar quando a boca abre (`peso` diz quanto). */
  boca: boolean;
  /** Fração do deslocamento da boca que este vértice acompanha (0 a 1). */
  peso: number;
  /** Vértice de destaque em âmbar, sobre a malha ciano. */
  destaque: boolean;
  /** Pálpebra superior: desce quando o avatar pisca. */
  palpebra: boolean;
}

export interface Malha {
  vertices: Vertice[];
  /** Todas as arestas da malha. */
  arestas: [number, number][];
  /** Linhas fortes (contorno, olhos, sobrancelhas, nariz, boca), também presentes em `arestas`. */
  contornos: [number, number][];
  /** Contorno da cavidade da boca, em ordem, para preencher quando a boca abre. */
  cavidadeBoca: number[];
  /** Vértices do centro das íris. */
  iris: number[];
}

interface Opcoes {
  ambar?: boolean;
  peso?: number;
  palpebra?: boolean;
}

const EIXO = 464;
const ESCALA = 770;
const ORIGEM_Y = 806;
const ABERTURA_MAXIMA = 0.1;

// Pontos do lado esquerdo do rosto, no recorte 2x: [nome, x, y, opções].
const LADO: [string, number, number, Opcoes?][] = [
  // Crânio e mandíbula
  ['cr1', 330, 60],
  ['cr2', 258, 100],
  ['cr3', 178, 187],
  ['cr4', 105, 248],
  ['cr5', 76, 340],
  ['cr6', 80, 440],
  ['cr7', 132, 515],
  ['cr8', 140, 640],
  ['cr9', 155, 760],
  ['cr10', 183, 918, { ambar: true, peso: 0.2 }],
  ['cr11', 215, 990, { peso: 0.3 }],
  ['cr12', 290, 1065, { peso: 0.4 }],
  ['cr13', 360, 1118, { ambar: true, peso: 0.8 }],
  // Testa
  ['te1', 310, 172, { ambar: true }],
  ['te2', 205, 242, { ambar: true }],
  ['te3', 232, 338, { ambar: true }],
  ['te4', 240, 402, { ambar: true }],
  ['te5', 337, 302],
  ['te6', 390, 118],
  ['te7', 162, 385],
  ['te8', 130, 295],
  // Sobrancelha
  ['sb1', 188, 465],
  ['sb2', 250, 438],
  ['sb3', 320, 432],
  ['sb4', 388, 440, { ambar: true }],
  ['sb5', 380, 482],
  ['sb6', 300, 470],
  ['sb7', 200, 490],
  // Olho
  ['ol1', 222, 572],
  ['ol2', 262, 548, { palpebra: true }],
  ['ol3', 310, 540, { palpebra: true }],
  ['ol4', 350, 550, { palpebra: true }],
  ['ol5', 382, 570],
  ['ol6', 340, 592],
  ['ol7', 290, 592],
  ['ol8', 250, 585],
  ['iris', 300, 566],
  // Nariz
  ['na1', 431, 537, { ambar: true }],
  ['na2', 428, 620],
  ['na3', 420, 740],
  ['na4', 383, 710],
  ['na5', 400, 765],
  ['na6', 435, 778],
  // Bochecha
  ['bo1', 294, 650],
  ['bo2', 205, 632, { ambar: true }],
  ['bo3', 230, 738, { ambar: true }],
  ['bo4', 300, 850, { peso: 0.1 }],
  ['bo5', 250, 915, { ambar: true, peso: 0.2 }],
  ['bo6', 285, 993, { peso: 0.5 }],
  ['bo7', 380, 997, { peso: 0.6 }],
  ['bo9', 162, 567],
  ['bo10', 380, 612],
  ['bo11', 332, 760],
  // Boca
  ['bc1', 298, 885, { peso: 0.12 }],
  ['bc2', 410, 862],
  ['bc3', 405, 892, { peso: 0.45 }],
  ['bc4', 410, 928, { peso: 0.95 }],
  ['bc5', 330, 858],
  ['bc6', 335, 905, { peso: 0.5 }],
  ['qx', 403, 938, { ambar: true, peso: 0.9 }],
  // Orelha
  ['or1', 68, 520, { ambar: true }],
  ['or2', 45, 548, { ambar: true }],
  ['or3', 58, 650, { ambar: true }],
  ['or4', 100, 745, { ambar: true }],
  ['or5', 150, 772, { ambar: true }],
  ['or6', 98, 598],
  ['or7', 95, 700],
];

// Pontos no eixo do rosto: [nome, y, opções].
const CENTRO: [string, number, Opcoes?][] = [
  ['ctopo', 40],
  ['ct1', 145],
  ['ct2', 190],
  ['ct3', 345],
  ['cglab', 470],
  ['cnariz', 520],
  ['cponta', 790],
  ['cfiltro', 830],
  ['clsup', 872],
  ['cllinha', 896, { peso: 0.5 }],
  ['clinf', 940, { peso: 1 }],
  ['cqueixo1', 1075, { ambar: true, peso: 0.9 }],
  ['cqueixo', 1135, { peso: 0.9 }],
];

// Pescoço, ombros e peito: coordenadas da imagem original (864 x 1152), convertidas para o recorte 2x.
const doOriginal = (ox: number, oy: number): [number, number] => [(ox - 200) * 2, (oy - 220) * 2];

const BUSTO_LADO: [string, number, number, Opcoes?][] = [
  ['pe1', 305, 775],
  ['pe2', 312, 830],
  ['pe3', 372, 850],
  ['om1', 247, 818],
  ['om2', 137, 858, { ambar: true }],
  ['om3', 225, 858],
  ['om4', 178, 915],
  ['om5', 268, 915],
  ['tr1', 326, 965],
  ['tr2', 365, 912],
];
const BUSTO_CENTRO: [string, number][] = [
  ['bp1', 838],
  ['bp2', 925],
  ['bp3', 1008],
];

const LINHAS_L: string[][] = [
  ['sb1', 'sb2', 'sb3', 'sb4', 'sb5', 'sb6', 'sb7', 'sb1'],
  ['ol1', 'ol2', 'ol3', 'ol4', 'ol5', 'ol6', 'ol7', 'ol8', 'ol1'],
  ['na1', 'na2', 'na3'],
  ['na4', 'na5', 'na6', 'cponta'],
  ['cr7', 'or1', 'or2', 'or3', 'or4', 'or5', 'cr9'],
  ['bc1', 'bc2', 'clsup'],
  ['bc1', 'bc3', 'cllinha'],
  ['bc1', 'bc4', 'clinf'],
];

const nomeL = (n: string) => (/^c[a-z0-9]+$/.test(n) && CENTRO_NOMES.has(n) ? n : `${n}L`);
const CENTRO_NOMES = new Set([...CENTRO.map((c) => c[0]), ...BUSTO_CENTRO.map((c) => c[0])]);
const nomeR = (n: string) => (CENTRO_NOMES.has(n) ? n : `${n}R`);

/** Profundidade (z, para a frente) em função da posição, para o balanço da cabeça parecer 3D. */
function profundidade(x: number, y: number, nome: string): number {
  if (nome.startsWith('or')) return -0.06;
  if (nome.startsWith('pe') || nome.startsWith('om') || nome.startsWith('tr') || nome.startsWith('bp')) {
    return -0.04 + 0.1 * Math.max(0, 1 - Math.abs(x) / 0.8);
  }
  const r = Math.hypot(x / 0.56, (y + 0.28) / 0.72);
  let z = 0.32 * Math.sqrt(Math.max(0, 1 - r * r));
  z += 0.24 * Math.exp(-((x / 0.09) ** 2) - (((y + 0.06) / 0.2) ** 2)); // nariz
  z += 0.04 * Math.exp(-(((y + 0.43) / 0.05) ** 2)) * Math.max(0, 1 - Math.abs(x) / 0.5); // sobrancelhas
  z += 0.05 * Math.exp(-((x / 0.2) ** 2) - (((y - 0.12) / 0.06) ** 2)); // lábios
  z += 0.05 * Math.exp(-((x / 0.2) ** 2) - (((y - 0.4) / 0.05) ** 2)); // queixo
  return z;
}

function dentro(poligono: [number, number][], x: number, y: number): boolean {
  let aberto = false;
  for (let i = 0, j = poligono.length - 1; i < poligono.length; j = i++) {
    const [xi, yi] = poligono[i];
    const [xj, yj] = poligono[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) aberto = !aberto;
  }
  return aberto;
}

type Triangulo = [number, number, number];

/** Triangulação de Delaunay (Bowyer-Watson). Suficiente para algumas centenas de pontos. */
function triangular(pontos: { x: number; y: number }[]): Triangulo[] {
  const n = pontos.length;
  const xs = pontos.map((p) => p.x);
  const ys = pontos.map((p) => p.y);
  const meioX = (Math.min(...xs) + Math.max(...xs)) / 2;
  const meioY = (Math.min(...ys) + Math.max(...ys)) / 2;
  const d = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) * 20;
  const todos = [
    ...pontos,
    { x: meioX - d, y: meioY - d },
    { x: meioX, y: meioY + d },
    { x: meioX + d, y: meioY - d },
  ];
  const circulo = (t: Triangulo) => {
    const [a, b, c] = t.map((i) => todos[i]);
    const det = 2 * (a.x * (b.y - c.y) + b.x * (c.y - a.y) + c.x * (a.y - b.y));
    const ux =
      ((a.x ** 2 + a.y ** 2) * (b.y - c.y) +
        (b.x ** 2 + b.y ** 2) * (c.y - a.y) +
        (c.x ** 2 + c.y ** 2) * (a.y - b.y)) /
      det;
    const uy =
      ((a.x ** 2 + a.y ** 2) * (c.x - b.x) +
        (b.x ** 2 + b.y ** 2) * (a.x - c.x) +
        (c.x ** 2 + c.y ** 2) * (b.x - a.x)) /
      det;
    return { x: ux, y: uy, r2: (a.x - ux) ** 2 + (a.y - uy) ** 2 };
  };
  let triangulos: { t: Triangulo; c: { x: number; y: number; r2: number } }[] = [
    { t: [n, n + 1, n + 2], c: circulo([n, n + 1, n + 2]) },
  ];
  for (let i = 0; i < n; i++) {
    const p = todos[i];
    const ruins = triangulos.filter(({ c }) => (p.x - c.x) ** 2 + (p.y - c.y) ** 2 < c.r2 * (1 - 1e-12));
    const contagem = new Map<string, [number, number]>();
    const vezes = new Map<string, number>();
    for (const { t } of ruins) {
      for (const [u, v] of [
        [t[0], t[1]],
        [t[1], t[2]],
        [t[2], t[0]],
      ] as [number, number][]) {
        const chave = u < v ? `${u}-${v}` : `${v}-${u}`;
        contagem.set(chave, [u, v]);
        vezes.set(chave, (vezes.get(chave) ?? 0) + 1);
      }
    }
    triangulos = triangulos.filter((x) => !ruins.includes(x));
    for (const [chave, [u, v]] of contagem) {
      if (vezes.get(chave) !== 1) continue;
      const t: Triangulo = [u, v, i];
      triangulos.push({ t, c: circulo(t) });
    }
  }
  return triangulos.map(({ t }) => t).filter((t) => t.every((i) => i < n));
}

const chaveAresta = (a: number, b: number) => (a < b ? `${a}-${b}` : `${b}-${a}`);

/** Gera a cabeça, o pescoço e os ombros, com a face voltada para +z. */
export function gerarMalhaCabeca(): Malha {
  const vertices: Vertice[] = [];
  const indice = new Map<string, number>();
  const adicionar = (nome: string, cx: number, cy: number, opc: Opcoes = {}) => {
    const x = (cx - EIXO) / ESCALA;
    const y = (cy - ORIGEM_Y) / ESCALA;
    const peso = opc.peso ?? 0;
    indice.set(nome, vertices.length);
    vertices.push({
      x,
      y,
      z: profundidade(x, y, nome),
      boca: peso > 0,
      peso,
      destaque: opc.ambar === true,
      palpebra: opc.palpebra === true,
    });
  };

  for (const [nome, cx, cy, opc] of LADO) {
    adicionar(`${nome}L`, cx, cy, opc);
    adicionar(`${nome}R`, 2 * EIXO - cx, cy, opc);
  }
  for (const [nome, cy, opc] of CENTRO) adicionar(nome, EIXO, cy, opc);
  for (const [nome, ox, oy, opc] of BUSTO_LADO) {
    const [cx, cy] = doOriginal(ox, oy);
    adicionar(`${nome}L`, cx, cy, opc);
    adicionar(`${nome}R`, 2 * EIXO - cx, cy, opc);
  }
  for (const [nome, oy] of BUSTO_CENTRO) {
    const [cx, cy] = doOriginal(432, oy);
    adicionar(nome, cx, cy);
  }

  const i = (nome: string) => {
    const achado = indice.get(nome);
    if (achado === undefined) throw new Error(`Ponto da malha inexistente: ${nome}`);
    return achado;
  };

  // Silhuetas, para descartar triângulos fora do corpo (centroide fora de todas).
  const poligonoLado = (nomes: string[], lado: 'L' | 'R') => nomes.map((n) => i(CENTRO_NOMES.has(n) ? n : `${n}${lado}`));
  const cabeca = [
    ...poligonoLado(['ctopo', 'cr1', 'cr2', 'cr3', 'cr4', 'cr5', 'cr6', 'cr7', 'cr8', 'cr9', 'cr10', 'cr11', 'cr12', 'cr13'], 'L'),
    i('cqueixo'),
    ...poligonoLado(['cr13', 'cr12', 'cr11', 'cr10', 'cr9', 'cr8', 'cr7', 'cr6', 'cr5', 'cr4', 'cr3', 'cr2', 'cr1'], 'R'),
  ];
  const orelha = (lado: 'L' | 'R') => poligonoLado(['cr7', 'or1', 'or2', 'or3', 'or4', 'or5', 'cr9'], lado);
  const busto = [
    ...poligonoLado(['cr12', 'pe1', 'om2', 'om4', 'tr1', 'bp3'], 'L'),
    ...poligonoLado(['tr1', 'om4', 'om2', 'pe1', 'cr12'], 'R'),
  ];
  const poligonos = [cabeca, orelha('L'), orelha('R'), busto].map((ids) =>
    ids.map((id) => [vertices[id].x, vertices[id].y] as [number, number]),
  );

  const conjunto = new Set<string>();
  const arestas: [number, number][] = [];
  const somar = (a: number, b: number, lista: [number, number][], dedupe: Set<string>) => {
    const chave = chaveAresta(a, b);
    if (dedupe.has(chave)) return;
    dedupe.add(chave);
    lista.push([a, b]);
  };

  for (const [a, b, c] of triangular(vertices)) {
    const cx = (vertices[a].x + vertices[b].x + vertices[c].x) / 3;
    const cy = (vertices[a].y + vertices[b].y + vertices[c].y) / 3;
    if (!poligonos.some((p) => dentro(p, cx, cy))) continue;
    const longa = [
      [a, b],
      [b, c],
      [c, a],
    ].some(([u, v]) => Math.hypot(vertices[u].x - vertices[v].x, vertices[u].y - vertices[v].y) > 0.62);
    if (longa) continue;
    somar(a, b, arestas, conjunto);
    somar(b, c, arestas, conjunto);
    somar(c, a, arestas, conjunto);
  }

  const contornos: [number, number][] = [];
  const vistos = new Set<string>();
  const cadeia = (ids: number[], fechar = false) => {
    const lista = fechar ? [...ids, ids[0]] : ids;
    for (let k = 0; k + 1 < lista.length; k++) {
      somar(lista[k], lista[k + 1], contornos, vistos);
      somar(lista[k], lista[k + 1], arestas, conjunto);
    }
  };
  cadeia(cabeca, true);
  for (const linha of LINHAS_L) {
    for (const lado of ['L', 'R'] as const) {
      cadeia(linha.map((n) => i(CENTRO_NOMES.has(n) ? n : `${n}${lado}`)));
    }
  }
  cadeia([
    i('cr12L'), i('pe1L'), i('om2L'), i('om4L'), i('tr1L'), i('bp3'),
    i('tr1R'), i('om4R'), i('om2R'), i('pe1R'), i('cr12R'),
  ]);

  const cavidadeBoca = [
    i('bc1L'), i('bc2L'), i('clsup'), i('bc2R'), i('bc1R'), i('bc4R'), i('clinf'), i('bc4L'),
  ];
  return { vertices, arestas, contornos, cavidadeBoca, iris: [i('irisL'), i('irisR')] };
}

/** Mantém `mouthOpen` no intervalo 0 a 1. Valores não numéricos viram 0. */
export function clampBoca(valor: number): number {
  if (!Number.isFinite(valor)) return 0;
  return Math.min(1, Math.max(0, valor));
}

/** Devolve novas posições: lábio inferior, queixo e mandíbula descem conforme `mouthOpen` e o peso de cada um. */
export function deslocarBoca(malha: Malha, mouthOpen: number): Vertice[] {
  const abertura = clampBoca(mouthOpen);
  return malha.vertices.map((v) =>
    v.boca
      ? { ...v, y: v.y + abertura * v.peso * ABERTURA_MAXIMA, z: v.z + abertura * v.peso * 0.02 }
      : v,
  );
}

/** Desce as pálpebras superiores (`fechamento` de 0 a 1) para o avatar piscar. */
export function piscar(vertices: readonly Vertice[], fechamento: number): Vertice[] {
  const f = clampBoca(fechamento);
  return vertices.map((v) => (v.palpebra && f > 0 ? { ...v, y: v.y + f * 0.03 } : v));
}
