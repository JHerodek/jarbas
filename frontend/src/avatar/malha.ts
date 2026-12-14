/**
 * Malha wireframe do Alfred, de frente, seguindo a imagem de referência (`docs/design/referencia-avatar.png`):
 * cabeça facetada, sobrancelhas, olhos amendoados, nariz, boca fechada, orelhas, pescoço e ombros em V.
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
  /** Vértices dos botões da camisa. */
  botoes: number[];
}

interface Opcoes {
  ambar?: boolean;
  peso?: number;
  palpebra?: boolean;
}

const ABERTURA_MAXIMA = 0.1;

type Ponto = [string, number, number, Opcoes?];
const A = { ambar: true };

// Pontos no eixo do rosto (x = 0).
const EIXO_PONTOS: Ponto[] = [
  ['ctopo', 0, -0.995],
  ['ct1', 0, -0.858],
  ['te3', 0, -0.74],
  ['ct2', 0, -0.599],
  ['cg', 0, -0.46],
  ['cponta', 0, -0.021],
  ['cmu', 0, 0.0],
  ['cup', 0, 0.086, { peso: 0.2 }],
  ['cmb', 0, 0.117, { peso: 0.5 }],
  ['clow', 0, 0.174, { peso: 1 }],
  ['cn0', 0, 0.26, { peso: 0.3 }],
  ['cn1', 0, 0.349, { peso: 0.9 }],
  ['cqueixo', 0, 0.427, { peso: 0.9 }],
  ['cbu1', 0, 0.58],
  ['cb4', 0, 0.685],
  ['cb5', 0, 0.885],
  ['cul', 0, 0.2, { peso: 0.9 }],
  ['cbu3', 0, 0.79],
  ['cbu2', 0, 0.98, A],
];

// Pontos do lado direito (x > 0); o lado esquerdo é o espelho, com sufixo L e R.
const LADO_PONTOS: Ponto[] = [
  // Crânio e mandíbula (medidos na imagem de referência)
  ['cr1', 0.174, -0.97],
  ['cr2', 0.268, -0.917],
  ['cr3', 0.371, -0.804],
  ['cr4', 0.466, -0.725],
  ['cr5', 0.504, -0.605],
  ['cr6', 0.499, -0.475],
  ['cr7', 0.431, -0.378],
  ['cr8', 0.421, -0.216],
  ['cr9', 0.401, -0.06],
  ['cr10', 0.365, 0.145, { ambar: true, peso: 0.1 }],
  ['cr11', 0.323, 0.239, { ambar: true, peso: 0.3 }],
  ['cr12', 0.226, 0.336, { ambar: true, peso: 0.6 }],
  ['cr13', 0.135, 0.405, { ambar: true, peso: 0.85 }],
  // Testa
  ['te1', 0.2, -0.823, A],
  ['te2', 0.336, -0.733, A],
  ['tf3', 0.301, -0.608, A],
  ['tf4', 0.291, -0.525, A],
  ['te5', 0.165, -0.655],
  ['ex1', 0.1, -0.72],
  ['ex2', 0.42, -0.58, A],
  // Sobrancelhas
  ['br1', 0.099, -0.465, A],
  ['br2', 0.187, -0.486],
  ['br3', 0.278, -0.478],
  ['br4', 0.358, -0.443],
  ['bl1', 0.109, -0.421],
  ['bl2', 0.213, -0.436],
  ['bl3', 0.343, -0.41],
  // Olhos (aumentados em relação à imagem)
  ['oi', 0.075, -0.303],
  ['ol2', 0.129, -0.347, { palpebra: true }],
  ['ol3', 0.197, -0.369, { palpebra: true }],
  ['ol4', 0.278, -0.353, { palpebra: true }],
  ['oo', 0.345, -0.3],
  ['ol7', 0.298, -0.271],
  ['ol8', 0.231, -0.256],
  ['ol6', 0.146, -0.256],
  ['iris', 0.214, -0.313],
  // Nariz
  ['na1', 0.043, -0.349],
  ['na2', 0.047, -0.242],
  ['na3', 0.065, -0.1],
  ['nw', 0.105, -0.065],
  ['nu', 0.07, -0.03],
  // Bigode (azul, como o resto do traço)
  ['mu2', 0.07, -0.005],
  ['mu3', 0.14, 0.01],
  ['mu4', 0.2, 0.04],
  ['mb3', 0.13, 0.04],
  ['mb2', 0.06, 0.025],
  // Boca larga, como na imagem
  ['mc', 0.216, 0.103, { peso: 0.15 }],
  ['mlu', 0.11, 0.078, { peso: 0.15 }],
  ['mlm', 0.11, 0.113, { peso: 0.5 }],
  ['mll', 0.12, 0.152, { peso: 0.9 }],
  // Orelha
  ['or1', 0.514, -0.371, A],
  ['or2', 0.544, -0.335, A],
  ['or3', 0.527, -0.203, A],
  ['or4', 0.473, -0.079, A],
  ['or5', 0.408, -0.044, A],
  // Faces, medidas na imagem
  ['bo1', 0.221, -0.203],
  ['bo2', 0.336, -0.226, A],
  ['bo3', 0.304, -0.088, A],
  ['bo4', 0.213, 0.057],
  ['bo5', 0.278, 0.142, A],
  ['bo6', 0.232, 0.243, { peso: 0.5 }],
  ['bo7', 0.109, 0.248, { peso: 0.6 }],
  ['bo9', 0.392, -0.31],
  ['bo10', 0.109, -0.252],
  ['bo11', 0.171, -0.06],
  ['ex3', 0.15, -0.16],
  ['ex7', 0.14, 0.15],
  ['jw1', 0.12, 0.31, { peso: 0.4 }],
  // Detalhes do rosto
  ['fw1', 0.07, -0.74],
  ['fw2', 0.17, -0.76],
  ['fw3', 0.27, -0.73],
  ['eb1', 0.14, -0.2],
  ['eb2', 0.21, -0.19],
  ['eb3', 0.29, -0.2],
  ['nf1', 0.15, -0.03],
  ['nf2', 0.2, 0.03],
  ['nf3', 0.245, 0.09],
  ['ei1', 0.48, -0.32],
  ['ei2', 0.49, -0.2],
  ['ei3', 0.45, -0.1],
  ['ul1', 0.08, 0.2, { peso: 0.9 }],
  // Camisa: gola, botões, pregas e costura do ombro
  ['co1', 0.2, 0.62],
  ['co2', 0.07, 0.47],
  ['co3', 0.16, 0.5],
  ['pk1', 0.035, 0.62],
  ['pk2', 0.035, 0.94],
  ['se1', 0.52, 0.66],
  ['se2', 0.46, 0.75],
  ['pl1', 0.4, 0.69],
  ['pl2', 0.28, 0.84],
  // Pescoço e ombros
  ['nk1', 0.3, 0.437],
  ['bu1', 0.44, 0.538],
  ['om3', 0.49, 0.63],
  ['sh', 0.7, 0.63, A],
  ['bu2', 0.6, 0.764],
  ['bu3', 0.25, 0.882],
  ['bi1', 0.14, 0.613],
  ['bi2', 0.16, 0.756, A],
  ['bi3', 0.39, 0.764],
  ['bi4', 0.28, 0.563],
];

const NOMES_EIXO = new Set(EIXO_PONTOS.map((p) => p[0]));
const BUSTO = /^(nk|cl|bu|sh|bi|om|lp|bw|cbu|cgar)/;

/** Profundidade (z, para a frente) em função da posição, para a cabeça parecer 3D. */
function profundidade(x: number, y: number, nome: string): number {
  if (nome.startsWith('or')) return -0.06;
  if (BUSTO.test(nome)) return -0.05 + 0.08 * Math.max(0, 1 - Math.abs(x) / 0.7);
  const r = Math.hypot(x / 0.45, (y + 0.2) / 0.8);
  let z = 0.32 * Math.sqrt(Math.max(0, 1 - r * r));
  z += 0.26 * Math.exp(-((x / 0.09) ** 2) - (((y + 0.03) / 0.18) ** 2)); // nariz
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
      y,
      z: profundidade(x, y / 0.84, nome),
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
  const cr = ['cr1', 'cr2', 'cr3', 'cr4', 'cr5', 'cr6', 'cr7', 'cr8', 'cr9', 'cr10', 'cr11', 'cr12', 'cr13'];
  // Cabeça: sai do topo, desce pelo lado direito, passa pelo queixo e sobe pelo esquerdo.
  const cabeca = [i('ctopo'), ...ids(cr, 'R'), i('cqueixo'), ...ids([...cr].reverse(), 'L')];
  cadeia(cabeca, { fechado: true, angular: true });
  dupla(['cr11', 'nk1'], { angular: true });
  // Busto
  const bustoLado = ['nk1', 'sh', 'bu2', 'bu3'];
  cadeia([...ids(bustoLado, 'L'), i('cbu2'), ...ids([...bustoLado].reverse(), 'R')], { angular: true });
  // Cabelo, orelhas, sobrancelhas
  dupla(['or1', 'or2', 'or3', 'or4', 'or5'], { ambar: true, angular: true });
  dupla(['br1', 'br2', 'br3', 'br4', 'bl3', 'bl2', 'bl1'], { fechado: true });
  // Olhos, pálpebra e olheiras
  dupla(['oi', 'ol2', 'ol3', 'ol4', 'oo', 'ol7', 'ol8', 'ol6'], { fechado: true });
  // Nariz e vincos
  dupla(['na1', 'na2', 'na3', 'nw', 'nu', 'cponta']);
  // Detalhes: rugas, olheiras, vincos, orelha, queixo
  dupla(['fw1', 'fw2', 'fw3'], { fino: true });
  dupla(['eb1', 'eb2', 'eb3'], { fino: true });
  dupla(['nf1', 'nf2', 'nf3'], { fino: true });
  dupla(['ei1', 'ei2', 'ei3'], { fino: true, ambar: true });
  cadeia([id('ul1', 'L'), i('cul'), id('ul1', 'R')], { fino: true });
  // Mandíbula em âmbar
  cadeia(
    [...ids(['cr10', 'cr11', 'cr12', 'cr13'], 'L'), i('cqueixo'), ...ids(['cr13', 'cr12', 'cr11', 'cr10'], 'R')],
    { angular: true, ambar: true },
  );
  // Camisa: gola aberta, carcela com botões, costura do ombro e pregas
  dupla(['nk1', 'co1', 'co2'], { angular: true });
  dupla(['co3', 'co1'], { angular: true, fino: true });
  dupla(['pk1', 'pk2'], { angular: true, fino: true });
  dupla(['bu1', 'se1', 'se2'], { angular: true, fino: true });
  dupla(['om3', 'pl1', 'pl2'], { angular: true, fino: true });
  // Pescoço em V: da base do pescoço até o centro do peito
  dupla(['nk1', 'cbu1'], { angular: true, fino: true });
  // Bigode: um laço fechado que cruza o filtro
  cadeia(
    [
      ...ids(['mu4', 'mu3', 'mu2'], 'L'),
      i('cmu'),
      ...ids(['mu2', 'mu3', 'mu4'], 'R'),
      ...ids(['mb3', 'mb2'], 'R'),
      ...ids(['mb2', 'mb3'], 'L'),
    ],
    { fechado: true },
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
    ...ids(['cr11', 'nk1', 'bu1', 'om3', 'sh', 'bu2', 'bu3'], 'L'),
    i('cbu2'),
    ...ids(['bu3', 'bu2', 'sh', 'om3', 'bu1', 'nk1', 'cr11'], 'R'),
  ];
  const orelha = (lado: 'L' | 'R') => ids(['cr7', 'or1', 'or2', 'or3', 'or4', 'or5', 'cr9'], lado);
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
    ].some(([u, v]) => Math.hypot(vertices[u].x - vertices[v].x, vertices[u].y - vertices[v].y) > 0.46);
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
  return { vertices, arestas, contornos, tracos, cavidadeBoca, iris: [id('iris', 'L'), id('iris', 'R')], botoes: [i('cb4'), i('cb5'), i('cbu3')] };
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
