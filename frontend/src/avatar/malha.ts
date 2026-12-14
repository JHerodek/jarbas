/**
 * Malha wireframe de um mordomo idoso e distinto, de frente, em estilo de desenho animado dos anos 90:
 * rosto longo e anguloso, testa alta com cabelo só nas laterais, sobrancelhas arqueadas, pálpebras pesadas,
 * nariz longo, bigode fino, queixo firme, colarinho alto e gravata-borboleta. É uma homenagem estilizada,
 * não um retrato de personagem nenhum.
 *
 * Os traços (`tracos`) são curvas suaves escritas à mão, desenhadas por cima de uma malha fina de
 * facetas (Delaunay) que só dá volume. Coordenadas: x para a direita, y para baixo, unidade ≈ metade da
 * altura da cabeça; a face aponta para +z. Pura: sem DOM, testável no Node.
 */

export interface Vertice {
  x: number;
  y: number;
  z: number;
  /** Vértices que descem com o maxilar quando a boca abre (`peso` diz quanto). */
  boca: boolean;
  /** Fração do deslocamento da boca que este vértice acompanha (0 a 1). */
  peso: number;
  /** Vértice de destaque em âmbar. */
  destaque: boolean;
  /** Pálpebra superior: desce quando o avatar pisca. */
  palpebra: boolean;
}

/** Um traço desenhado como curva suave pelos vértices `ids`. */
export interface Traco {
  ids: number[];
  fechado: boolean;
  ambar: boolean;
  /** Traço secundário (rugas, vinco da pálpebra): mais fino e discreto. */
  fino: boolean;
  /** Segmentos retos (contorno facetado, como num modelo low-poly) em vez de curva. */
  angular: boolean;
}

export interface Malha {
  vertices: Vertice[];
  /** Arestas da malha de facetas e dos traços. */
  arestas: [number, number][];
  /** Arestas dos traços (também presentes em `arestas`). */
  contornos: [number, number][];
  /** Curvas suaves dos traços. */
  tracos: Traco[];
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

const ABERTURA_MAXIMA = 0.1;
/** Achata o desenho na vertical: rosto longo, mas não esticado. */
const ACHATAR_Y = 0.84;

type Ponto = [string, number, number, Opcoes?];
const A = { ambar: true };

// Pontos no eixo do rosto (x = 0).
const EIXO_PONTOS: Ponto[] = [
  ['ctopo', 0, -1.0],
  ['te3', 0, -0.8],
  ['ct2', 0, -0.55],
  ['cg', 0, -0.38],
  ['cponta', 0, 0.04],
  ['cmu', 0, 0.095, A],
  ['cup', 0, 0.215, { peso: 0.2 }],
  ['cmb', 0, 0.245, { peso: 0.5 }],
  ['clow', 0, 0.3, { peso: 1 }],
  ['cn0', 0, 0.32, { peso: 0.3 }],
  ['cn1', 0, 0.42, { peso: 0.9 }],
  ['cqueixo', 0, 0.56, { peso: 0.9 }],
  ['cgar', 0, 0.8, A],
  ['cbu1', 0, 1.12],
  ['cbu2', 0, 1.32],
];

// Pontos do lado direito (x > 0); o lado esquerdo é o espelho, com sufixo L e R.
const LADO_PONTOS: Ponto[] = [
  // Crânio e mandíbula
  ['cr1', 0.22, -0.97],
  ['cr2', 0.36, -0.86],
  ['cr3', 0.43, -0.68],
  ['cr4', 0.44, -0.5],
  ['cr5', 0.42, -0.3],
  ['cr6', 0.41, -0.1],
  ['cr7', 0.37, 0.12, { peso: 0.1 }],
  ['cr8', 0.31, 0.33, { peso: 0.3 }],
  ['cr9', 0.22, 0.47, { peso: 0.6 }],
  ['cr10', 0.11, 0.56, { peso: 0.85 }],
  ['cn2', 0.12, 0.42, { peso: 0.75 }],
  // Cabelo nas laterais (a coroa é calva)
  ['hr1', 0.38, -0.78, A],
  ['hr2', 0.47, -0.62, A],
  ['hr3', 0.52, -0.42, A],
  ['hr4', 0.49, -0.32, A],
  ['hr5', 0.41, -0.4],
  ['hr6', 0.4, -0.58],
  // Testa alta
  ['te1', 0.2, -0.82, A],
  ['te2', 0.3, -0.64, A],
  ['te5', 0.27, -0.5],
  // Sobrancelhas arqueadas
  ['br1', 0.07, -0.4],
  ['br2', 0.16, -0.45, A],
  ['br3', 0.27, -0.43],
  ['br4', 0.34, -0.37],
  // Olhos de pálpebra pesada
  ['oi', 0.1, -0.27],
  ['ol2', 0.15, -0.315, { palpebra: true }],
  ['ol3', 0.225, -0.325, { palpebra: true }],
  ['oo', 0.31, -0.28],
  ['ol7', 0.24, -0.245],
  ['ol6', 0.16, -0.245],
  ['iris', 0.205, -0.285],
  ['lc1', 0.1, -0.35],
  ['lc2', 0.2, -0.37],
  ['lc3', 0.3, -0.33],
  ['eb1', 0.12, -0.2],
  ['eb2', 0.22, -0.19],
  ['eb3', 0.3, -0.21],
  // Nariz longo
  ['na1', 0.05, -0.34],
  ['na2', 0.06, -0.15],
  ['na3', 0.075, -0.05],
  ['nw', 0.125, 0.0],
  ['nu', 0.07, 0.05],
  ['nf1', 0.14, 0.03],
  ['nf2', 0.18, 0.11],
  ['nf3', 0.21, 0.2],
  // Bigode fino
  ['mu2', 0.06, 0.085, A],
  ['mu3', 0.13, 0.1, A],
  ['mu4', 0.19, 0.135, A],
  ['mb3', 0.13, 0.125, A],
  ['mb2', 0.06, 0.115, A],
  // Boca
  ['mc', 0.11, 0.255, { peso: 0.12 }],
  ['mlu', 0.06, 0.225, { peso: 0.15 }],
  ['mlm', 0.06, 0.248, { peso: 0.5 }],
  ['mll', 0.06, 0.29, { peso: 0.9 }],
  // Orelha
  ['or1', 0.44, -0.34, A],
  ['or2', 0.52, -0.28, A],
  ['or3', 0.54, -0.15, A],
  ['or4', 0.47, -0.03, A],
  ['or5', 0.41, 0.02, A],
  // Faces, para dar volume
  ['ch1', 0.33, -0.12],
  ['ch2', 0.3, 0.06],
  ['ch3', 0.3, 0.22],
  ['ch4', 0.2, 0.34, { peso: 0.4 }],
  // Pescoço, colarinho, gravata-borboleta, paletó
  ['nk1', 0.26, 0.64],
  ['cl2', 0.21, 0.76],
  ['bw1', 0.15, 0.745, A],
  ['bw2', 0.15, 0.865, A],
  ['bu1', 0.46, 0.8],
  ['sh', 0.66, 0.98, A],
  ['bu2', 0.6, 1.2],
  ['bu3', 0.32, 1.27],
  ['bi1', 0.36, 0.95],
  ['bi2', 0.2, 1.1],
  ['bi3', 0.46, 1.12],
  ['lp1', 0.31, 0.8],
  ['lp2', 0.13, 1.02],
];

const NOMES_EIXO = new Set(EIXO_PONTOS.map((p) => p[0]));
const BUSTO = /^(nk|cl|bu|sh|bi|lp|bw|cbu|cgar)/;

/** Profundidade (z, para a frente) em função da posição, para a cabeça parecer 3D. */
function profundidade(x: number, y: number, nome: string): number {
  if (nome.startsWith('or')) return -0.06;
  if (BUSTO.test(nome)) return -0.05 + 0.08 * Math.max(0, 1 - Math.abs(x) / 0.7);
  const r = Math.hypot(x / 0.45, (y + 0.2) / 0.8);
  let z = 0.32 * Math.sqrt(Math.max(0, 1 - r * r));
  z += 0.26 * Math.exp(-((x / 0.09) ** 2) - (((y - 0.03) / 0.18) ** 2)); // nariz
  z += 0.03 * Math.exp(-(((y + 0.42) / 0.06) ** 2)) * Math.max(0, 1 - Math.abs(x) / 0.4); // sobrancelhas
  z += 0.03 * Math.exp(-((x / 0.15) ** 2) - (((y - 0.22) / 0.06) ** 2)); // lábios
  z += 0.04 * Math.exp(-((x / 0.15) ** 2) - (((y - 0.5) / 0.07) ** 2)); // queixo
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

/** Gera a cabeça, o pescoço e o busto, com a face voltada para +z. */
export function gerarMalhaCabeca(): Malha {
  const vertices: Vertice[] = [];
  const indice = new Map<string, number>();
  const adicionar = (nome: string, x: number, y: number, opc: Opcoes = {}) => {
    const peso = opc.peso ?? 0;
    indice.set(nome, vertices.length);
    vertices.push({
      x,
      y: y * ACHATAR_Y,
      z: profundidade(x, y, nome),
      boca: peso > 0,
      peso,
      destaque: opc.ambar === true,
      palpebra: opc.palpebra === true,
    });
  };
  for (const [nome, x, y, opc] of EIXO_PONTOS) adicionar(nome, x, y, opc);
  for (const [nome, x, y, opc] of LADO_PONTOS) {
    adicionar(`${nome}R`, x, y, opc);
    adicionar(`${nome}L`, -x, y, opc);
  }

  const i = (nome: string) => {
    const achado = indice.get(nome);
    if (achado === undefined) throw new Error(`Ponto da malha inexistente: ${nome}`);
    return achado;
  };
  // 'cr3:R' vira 'cr3R'; pontos do eixo ficam como estão.
  const id = (token: string, lado: 'L' | 'R') => i(NOMES_EIXO.has(token) ? token : `${token}${lado}`);
  const ids = (tokens: string[], lado: 'L' | 'R') => tokens.map((t) => id(t, lado));
  const tracos: Traco[] = [];
  const cadeia = (lista: number[], opc: Partial<Omit<Traco, 'ids'>> = {}) => {
    tracos.push({ ids: lista, fechado: false, ambar: false, fino: false, angular: false, ...opc });
  };
  /** O mesmo traço nos dois lados do rosto. */
  const dupla = (tokens: string[], opc: Partial<Omit<Traco, 'ids'>> = {}) => {
    cadeia(ids(tokens, 'R'), opc);
    cadeia(ids(tokens, 'L'), opc);
  };
  const cr = ['cr1', 'cr2', 'cr3', 'cr4', 'cr5', 'cr6', 'cr7', 'cr8', 'cr9', 'cr10'];
  // Cabeça: sai do topo, desce pelo lado direito, passa pelo queixo e sobe pelo esquerdo.
  const cabeca = [i('ctopo'), ...ids(cr, 'R'), i('cqueixo'), ...ids([...cr].reverse(), 'L')];
  cadeia(cabeca, { fechado: true, angular: true });
  dupla(['cr8', 'nk1'], { angular: true });
  // Busto
  const bustoLado = ['nk1', 'bu1', 'sh', 'bu2', 'bu3'];
  cadeia([...ids(bustoLado, 'L'), i('cbu2'), ...ids([...bustoLado].reverse(), 'R')], { angular: true });
  dupla(['nk1', 'cl2', 'bw1']);
  dupla(['cgar', 'bw1', 'bw2'], { fechado: true, ambar: true });
  dupla(['lp1', 'lp2', 'cbu1'], { angular: true });
  // Cabelo, orelhas, sobrancelhas
  dupla(['hr1', 'hr2', 'hr3', 'hr4', 'hr5', 'hr6'], { fechado: true, ambar: true });
  dupla(['or1', 'or2', 'or3', 'or4', 'or5'], { ambar: true });
  dupla(['br1', 'br2', 'br3', 'br4']);
  // Olhos, pálpebra e olheiras
  dupla(['oi', 'ol2', 'ol3', 'oo', 'ol7', 'ol6'], { fechado: true });
  dupla(['lc1', 'lc2', 'lc3'], { fino: true });
  dupla(['eb1', 'eb2', 'eb3'], { fino: true });
  // Nariz e vincos
  dupla(['na1', 'na2', 'na3', 'nw', 'nu', 'cponta']);
  dupla(['nf1', 'nf2', 'nf3'], { fino: true });
  // Bigode fino: um laço fechado nos dois lados do filtro
  cadeia(
    [
      ...ids(['mu4', 'mu3', 'mu2'], 'L'),
      i('cmu'),
      ...ids(['mu2', 'mu3', 'mu4'], 'R'),
      ...ids(['mb3', 'mb2'], 'R'),
      ...ids(['mb2', 'mb3'], 'L'),
    ],
    { fechado: true, ambar: true },
  );
  // Boca: lábio superior, linha da boca e lábio inferior, cruzando o eixo
  const boca = (meio: string, lado: string) => [
    id('mc', 'L'), id(lado, 'L'), i(meio), id(lado, 'R'), id('mc', 'R'),
  ];
  cadeia(boca('cup', 'mlu'));
  cadeia(boca('cmb', 'mlm'));
  cadeia(boca('clow', 'mll'));

  // Silhuetas, para descartar triângulos fora do corpo.
  const bustoPoligono = [
    ...ids(['cr8', 'nk1', 'bu1', 'sh', 'bu2', 'bu3'], 'L'),
    i('cbu2'),
    ...ids(['bu3', 'bu2', 'sh', 'bu1', 'nk1', 'cr8'], 'R'),
  ];
  const orelha = (lado: 'L' | 'R') => ids(['cr5', 'or1', 'or2', 'or3', 'or4', 'or5', 'cr7'], lado);
  const poligonos = [cabeca, bustoPoligono, orelha('L'), orelha('R')].map((lista) =>
    lista.map((k) => [vertices[k].x, vertices[k].y] as [number, number]),
  );

  const conjunto = new Set<string>();
  const arestas: [number, number][] = [];
  const somar = (a: number, b: number, lista: [number, number][], vistos: Set<string>) => {
    const chave = chaveAresta(a, b);
    if (vistos.has(chave)) return;
    vistos.add(chave);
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
    ].some(([u, v]) => Math.hypot(vertices[u].x - vertices[v].x, vertices[u].y - vertices[v].y) > 0.5);
    if (longa) continue;
    somar(a, b, arestas, conjunto);
    somar(b, c, arestas, conjunto);
    somar(c, a, arestas, conjunto);
  }

  const contornos: [number, number][] = [];
  const vistos = new Set<string>();
  for (const t of tracos) {
    const lista = t.fechado ? [...t.ids, t.ids[0]] : t.ids;
    for (let k = 0; k + 1 < lista.length; k++) {
      somar(lista[k], lista[k + 1], contornos, vistos);
      somar(lista[k], lista[k + 1], arestas, conjunto);
    }
  }

  const cavidadeBoca = [
    id('mc', 'L'), id('mlu', 'L'), i('cup'), id('mlu', 'R'), id('mc', 'R'),
    id('mll', 'R'), i('clow'), id('mll', 'L'),
  ];
  return { vertices, arestas, contornos, tracos, cavidadeBoca, iris: [id('iris', 'L'), id('iris', 'R')] };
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
