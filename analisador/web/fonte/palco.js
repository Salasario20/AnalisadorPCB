// Placa em 3D. Recebe a cena pronta do Python; não calcula nada elétrico.
import * as T from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { deBin } from './malha.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

export const CORES = { 'Corrigir': '#ff8d7d', 'Recomendação': '#ffd166', 'Em avaliação': '#b4bfc6', 'Ensaio': '#9cc8ff', 'Aceito': '#7ee8b1', 'Conforme': '#7ee8b1' };
const PLACA = {
  azul: ['#052a63', '#0d4488', '#f4f6f7'], verde: ['#06391f', '#0f5a33', '#f4f6f7'], preta: ['#16181a', '#2a2d30', '#f4f6f7'],
  vermelha: ['#7d1518', '#a3282b', '#f4f6f7'], branca: ['#dfe3e4', '#c6cccf', '#1a1d1f'],
};

// empurra a camada para a frente na profundidade, para não cintilar com a de baixo
const PUXA = (n) => ({ polygonOffset: true, polygonOffsetFactor: -n, polygonOffsetUnits: -n * 4 });

function forma(p) {
  const ler = (r) => { const v = []; for (let i = 0; i < r.length; i += 2) v.push(new T.Vector2(r[i], r[i + 1])); return v; };
  const s = new T.Shape(ler(p[0]));
  for (let i = 1; i < p.length; i++) s.holes.push(new T.Path(ler(p[i])));
  return s;
}

export class Palco {
  constructor(tela, aoClicar, buscarInterno) {
    this.tela = tela; this.aoClicar = aoClicar; this.buscarInterno = buscarInterno; this.vezInterno = 0;
    this.r = new T.WebGLRenderer({ canvas: tela, antialias: true, alpha: true, preserveDrawingBuffer: false });
    this.r.toneMapping = T.ACESFilmicToneMapping; this.r.toneMappingExposure = 1.05;
    this.cena = new T.Scene();
    this.cena.environment = new T.PMREMGenerator(this.r).fromScene(new RoomEnvironment(), 0.04).texture;
    this.cena.environmentIntensity = 0.42;
    const sol = new T.DirectionalLight('#ffffff', 1.9); sol.position.set(40, -60, 120); this.cena.add(sol);
    const sol2 = new T.DirectionalLight('#ffffff', 1.0); sol2.position.set(-40, 50, -120); this.cena.add(sol2);
    this.cam = new T.PerspectiveCamera(35, 1, 0.5, 5000); this.cam.up.set(0, 0, 1);
    this.ctl = new OrbitControls(this.cam, tela);
    this.ctl.enableDamping = false; this.ctl.addEventListener('change', () => this.pedir());
    // em computador lento, a resolução baixa só enquanto a placa está em movimento
    this.fator = 1; this.ctl.addEventListener('start', () => { this.voo = null; this.mexe = true; this.t0 = 0; clearTimeout(this.volta); });
    this.ctl.addEventListener('end', () => { this.mexe = false; if (this.fator < 1 && !this.giro) this.volta = setTimeout(() => { this.fator = 1; this.medir(); }, 180); });
    this.ver = { pecas: true, marcas: true, nomes: true }; this.cor = 'azul';
    this.grupo = null; this.itens = [];
    let ini = null;
    tela.addEventListener('pointerdown', (e) => { ini = [e.clientX, e.clientY, e.button]; });
    tela.addEventListener('pointerup', (e) => {
      if (ini && ini[2] === 0 && Math.hypot(e.clientX - ini[0], e.clientY - ini[1]) < 5) this.clique(e);
      ini = null;
    });
    new ResizeObserver(() => this.medir()).observe(tela.parentElement);
    this.medir();
  }

  medir() {
    const b = this.tela.parentElement.getBoundingClientRect();
    if (b.width < 2 || b.height < 2) return;
    this.r.setPixelRatio(Math.min(devicePixelRatio, 2) * this.fator); this.r.setSize(b.width, b.height, false);
    this.cam.aspect = b.width / b.height; this.cam.updateProjectionMatrix();
    // mudar o tamanho apaga a imagem: tem de redesenhar já, senão a tela pisca em preto a cada passo da divisória
    this.pintarQuadro(); this.pedir();
  }
  // Enquanto a análise roda, a placa gira devagar, um passo por quadro do monitor.
  // O passo usa o tempo médio entre quadros: um quadro atrasado não vira um salto.
  girar(liga) {
    cancelAnimationFrame(this.giro || 0); this.giro = 0; if (this.fator < 1) { this.fator = 1; this.medir(); }
    if (!liga || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    let antes = 0, parou = -1e9, vel = 0, media = 0; this.custo = this.quadros = 0;
    const passo = (t) => {
      this.giro = requestAnimationFrame(passo); const d = Math.min((t - (antes || t)) / 1000, 0.05); antes = t;
      // quem mexe na placa manda; o giro volta devagar depois que a pessoa solta
      if (this.mexe || this.voo) { parou = t; vel = 0; return; } if (t - parou < 1500 || !d) return;
      media = media ? media * 0.9 + d * 0.1 : d; vel = Math.min(1, vel + media / 0.8);
      this.cam.position.sub(this.ctl.target).applyAxisAngle(this.cam.up, media * 0.22 * vel).add(this.ctl.target);
      cancelAnimationFrame(this.quadro || 0); this.quadro = -1; this.ctl.update(); this.quadro = 0; this.pintarQuadro();
      if (++this.quadros > 20 && this.custo > 22 && this.fator > 0.5) { this.fator = Math.max(0.5, this.fator - 0.2); this.custo = this.quadros = 0; this.medir(); }
    }; this.giro = requestAnimationFrame(passo);
  }
  pedir() { if (!this.quadro) this.quadro = requestAnimationFrame((t) => { this.quadro = 0; this.ritmo(t); this.passo(t); this.pintarQuadro(); }); }
  ritmo(t) {
    if (!this.mexe) return; const d = t - (this.t0 || t); this.t0 = t; if (!d || d > 400) return;
    this.media = (this.media || d) * 0.8 + d * 0.2; this.quadros = (this.quadros || 0) + 1;
    if (this.quadros > 6 && this.media > 45 && this.fator > 0.5) { this.fator = Math.max(0.5, this.fator - 0.2); this.quadros = 0; this.medir(); }
  }
  gpu() { const g = this.r.getContext(), x = g.getExtension('WEBGL_debug_renderer_info'); return x ? g.getParameter(x.UNMASKED_RENDERER_WEBGL) : 'desconhecida'; }
  pintarQuadro() {
    const ini = performance.now();
    // o plano de corte acompanha a distância: evita cintilar de longe e cortar de perto
    this.cam.near = Math.max(0.1, this.cam.position.distanceTo(this.ctl.target) / 40); this.cam.updateProjectionMatrix();
    if (this.grupo) {
      const lado = this.cam.position.z >= -this.esp / 2 ? 'topo' : 'base';
      for (const s of this.gNomes.children) s.visible = s.userData.lado === lado;
      for (const s of this.gMarcas.children) s.visible = this.so ? s.userData.item === this.so : s.userData.lado === lado;
    }
    this.r.render(this.cena, this.cam);
    // ler um pixel obriga a GPU a terminar o quadro antes de ele ir para a janela (imagem em pedaços no Windows)
    const g = this.r.getContext(); g.readPixels(0, 0, 1, 1, g.RGBA, g.UNSIGNED_BYTE, this.px ??= new Uint8Array(4));
    const ms = Math.min(40, performance.now() - ini);  // um tranco isolado não baixa a resolução
    this.custo = this.custo ? this.custo * 0.8 + ms * 0.2 : ms;
  }
  passo(t) {
    if (!this.voo) return;
    // a câmera contorna a placa pelo lado mais curto; em linha reta ela atravessaria a placa
    const v = this.voo; v.t0 ??= t; const k = Math.min(1, (t - v.t0) / v.ms), s = k * k * (3 - 2 * k), m = (i) => v.o0[i] + v.d[i] * s, c = Math.cos(m(1)) * m(0);
    this.ctl.target.lerpVectors(v.a0, v.a1, s);
    if (k >= 1) this.cam.position.copy(v.p1); else this.cam.position.set(c * Math.cos(m(2)), c * Math.sin(m(2)), Math.sin(m(1)) * m(0)).add(this.ctl.target);
    if (k >= 1) this.voo = null;
    this.ctl.update(); this.pedir();
  }
  irPara(pos, alvo, ja) {
    if (ja || matchMedia('(prefers-reduced-motion: reduce)').matches) { this.voo = null; this.cam.position.copy(pos); this.ctl.target.copy(alvo); this.ctl.update(); this.pedir(); return; }
    // distância, elevação e azimute da câmera em relação ao alvo
    const esf = (p, o) => { const q = p.clone().sub(o), r = q.length(); return [r, Math.asin(q.z / r), Math.atan2(q.y, q.x)]; };
    const o0 = esf(this.cam.position, this.ctl.target), o1 = esf(pos, alvo), d = o1.map((x, i) => x - o0[i]); d[2] = Math.atan2(Math.sin(d[2]), Math.cos(d[2]));
    this.voo = { p1: pos, a0: this.ctl.target.clone(), a1: alvo, o0, d, ms: 450 + 550 * Math.abs(d[2]) / Math.PI }; this.pedir();
  }

  // ---------- montagem ----------
  limpar() {
    if (!this.grupo) return;
    this.grupo.traverse((o) => { o.geometry?.dispose(); for (const m of [o.material].flat()) { m?.map?.dispose(); m?.dispose(); } });
    this.cena.remove(this.grupo); this.grupo = null;
  }
  montar(c, manter) {
    this.limpar(); this.gMapa = this.mapa = null; this.dados = c; this.glb = null; this.geos = new Map();
    const g = this.grupo = new T.Group(); g.position.set(-c.centro[0], -c.centro[1], 0); this.cena.add(g);
    const e = this.esp = c.espessura; this.cobres = []; this.pecas = new Map();
    const [mask, trilha, tinta] = PLACA[this.cor];
    this.mMask = new T.MeshPhysicalMaterial({ color: mask, roughness: 0.6, clearcoat: 0.18, clearcoatRoughness: 0.4 });
    this.mTrilha = new T.MeshPhysicalMaterial({ color: trilha, roughness: 0.55, clearcoat: 0.18, clearcoatRoughness: 0.4, side: T.DoubleSide, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 });
    this.mTinta = new T.MeshStandardMaterial({ color: tinta, roughness: 0.9, side: T.DoubleSide, ...PUXA(5) });
    const lado = new T.MeshStandardMaterial({ color: '#b9a66f', roughness: 0.9 });
    const corpo = new T.Mesh(new T.ExtrudeGeometry(c.base.map(forma), { depth: e, bevelEnabled: false }), [this.mMask, lado]);
    corpo.position.z = -e; g.add(corpo); this.corpo = corpo;
    const z = { topo: 0.02, base: -e - 0.02 };
    for (const k of c.cobre) {
      const m = new T.Mesh(new T.ShapeGeometry(k.polis.map(forma)), this.mTrilha);
      m.position.z = k.face === 'dentro' ? -e * k.ordem / (c.camadas - 1) : z[k.face];
      m.visible = k.face !== 'dentro'; m.userData = { rede: k.rede, face: k.face, camada: k.camada }; g.add(m); this.cobres.push(m);
    }
    const ouro = this.mOuro = new T.MeshStandardMaterial({ color: '#d9b45a', metalness: 0.9, roughness: 0.32, side: T.DoubleSide, ...PUXA(4) });
    for (const k of c.pads) { const m = new T.Mesh(new T.ShapeGeometry(k.polis.map(forma)), ouro); m.position.z = k.face === 'topo' ? 0.05 : -e - 0.05; g.add(m); }
    if (c.furos.length) {
      const f = new T.InstancedMesh(new T.CircleGeometry(0.5, 16), new T.MeshBasicMaterial({ color: '#06090b', side: T.DoubleSide, ...PUXA(6) }), c.furos.length * 2), M = new T.Matrix4();
      c.furos.forEach(([x, y, d], i) => { for (const s of [0, 1]) { M.makeScale(d, d, 1); M.setPosition(x, y, s ? -e - 0.06 : 0.06); f.setMatrixAt(i * 2 + s, M); } }); g.add(f);
    }
    this.tintaDe(c, g);
    for (const k of c.tinta || []) if (k.polis.length) { const m = new T.Mesh(new T.ShapeGeometry(k.polis.map(forma)), this.mTinta); m.position.z = k.face === 'topo' ? 0.07 : -e - 0.07; g.add(m); }
    this.gPecas = new T.Group(); g.add(this.gPecas); this.gNomes = new T.Group(); g.add(this.gNomes);
    this.gMarcas = new T.Group(); g.add(this.gMarcas); this.gRealce = new T.Group(); g.add(this.gRealce);
    this.mats = {
      preto: new T.MeshStandardMaterial({ color: '#1d2023', roughness: 0.65 }), metal: new T.MeshStandardMaterial({ color: '#d5d9db', metalness: 0.9, roughness: 0.3 }),
      capa: new T.MeshStandardMaterial({ color: '#b08a5a', roughness: 0.6 }), res: new T.MeshStandardMaterial({ color: '#202326', roughness: 0.5 }),
      branco: new T.MeshStandardMaterial({ color: '#eceae2', roughness: 0.6 }), verde: new T.MeshStandardMaterial({ color: '#2f7d4a', roughness: 0.6 }),
      led: new T.MeshPhysicalMaterial({ color: '#f5ecc6', roughness: 0.25, transmission: 0, clearcoat: 1 }), azul: new T.MeshStandardMaterial({ color: '#2458a8', roughness: 0.5 }),
    };
    for (const p of c.pecas) this.gPecas.add(this.peca(p));
    this.aplicarVer(); if (!manter) this.vista('3d', true);
  }
  tintaDe(c, g) {
    for (const lado of ['topo', 'base']) {
      const v = [], ix = [];
      for (const [l, w, p] of c.serigrafia) {
        if (l !== lado) continue;
        for (let i = 0; i + 3 < p.length; i += 2) {
          const [x0, y0, x1, y1] = [p[i], p[i + 1], p[i + 2], p[i + 3]], n = Math.hypot(x1 - x0, y1 - y0); if (!n) continue;
          const ux = (x1 - x0) / n * w / 2, uy = (y1 - y0) / n * w / 2, b = v.length / 3;
          v.push(x0 - ux - uy, y0 - uy + ux, 0, x0 - ux + uy, y0 - uy - ux, 0, x1 + ux + uy, y1 + uy - ux, 0, x1 + ux - uy, y1 + uy + ux, 0);
          ix.push(b, b + 1, b + 2, b, b + 2, b + 3);
        }
      }
      if (!v.length) continue;
      const q = new T.BufferGeometry(); q.setAttribute('position', new T.Float32BufferAttribute(v, 3)); q.setIndex(ix); q.computeVertexNormals();
      const m = new T.Mesh(q, this.mTinta); m.position.z = lado === 'topo' ? 0.07 : -this.esp - 0.07; g.add(m);
    }
  }
  peca(p) {
    const G = new T.Group(), M = this.mats, { w, d, h } = p;
    const caixa = (a, b, c, m, x = 0, y = 0, z = c / 2) => { const o = new T.Mesh(new T.BoxGeometry(a, b, c), m); o.position.set(x, y, z); G.add(o); return o; };
    const cil = (r, c, m, x = 0, y = 0, z = c / 2) => { const o = new T.Mesh(new T.CylinderGeometry(r, r, c, 32), m); o.rotation.x = Math.PI / 2; o.position.set(x, y, z); G.add(o); return o; };
    const ang = p.rot * Math.PI / 180, ca = Math.cos(-ang), sa = Math.sin(-ang);
    const loc = p.pads.map(([x, y]) => { const a = x - p.x, b = y - p.y; return [a * ca - b * sa, a * sa + b * ca]; });
    if (p.forma === 'chip' || p.forma === 'led') {
      const t = w * 0.17;
      for (const s of [-1, 1]) caixa(t, d, h, M.metal, s * (w - t) / 2);
      if (p.forma === 'led') { caixa(w - 2 * t, d * 0.98, h * 0.4, M.branco); caixa(w - 2.4 * t, d * 0.8, h * 0.6, this.corLed(p.valor), 0, 0, h * 0.7); }
      else caixa(w - 2 * t, d * 0.99, h * 0.98, p.tipo === 'resistor' ? M.res : p.tipo === 'fusivel' ? M.verde : p.tipo === 'indutor' ? M.preto : M.capa);
    } else if (p.forma === 'ci') {
      caixa(w, d, h, M.preto, 0, 0, h / 2 + 0.08);
      for (const [x, y] of loc) {
        const fx = Math.max(-w / 2, Math.min(w / 2, x)), fy = Math.max(-d / 2, Math.min(d / 2, y)), n = Math.hypot(x - fx, y - fy); if (n < 0.1) continue;
        const hor = Math.abs(x - fx) > Math.abs(y - fy), esp = Math.min(0.4, this.passoDe(loc) * 0.45), s = hor ? Math.sign(x - fx) : Math.sign(y - fy);
        const pe = caixa(hor ? n * 0.7 : esp, hor ? esp : n * 0.7, 0.14, M.metal, hor ? x + s * n * 0.1 : x, hor ? y : y + s * n * 0.1, 0.12);
        const br = caixa(hor ? 0.14 : esp, hor ? esp : 0.14, h * 0.5, M.metal, hor ? fx + s * n * 0.55 : x, hor ? y : fy + s * n * 0.55, h * 0.3); void pe; void br;
        caixa(hor ? n * 0.6 : esp, hor ? esp : n * 0.6, 0.12, M.metal, hor ? fx + s * n * 0.28 : x, hor ? y : fy + s * n * 0.28, h * 0.55);
      }
      const l1 = loc[p.pads.findIndex((q) => q[2] === '1')];
      if (l1) { const o = new T.Mesh(new T.CircleGeometry(Math.min(w, d) * 0.06, 20), this.mTintaFraca ??= new T.MeshBasicMaterial({ color: '#8b9399' })); o.position.set(Math.sign(l1[0]) * w * 0.36 || -w * .36, Math.sign(l1[1]) * d * 0.38 || d * .38, h + 0.09); G.add(o); }
    } else if (p.forma === 'cristal') { caixa(w, d, h * 0.45, M.branco); caixa(w * 0.94, d * 0.92, h * 0.55, M.metal, 0, 0, h * 0.72); }
    else if (p.forma === 'usb') { caixa(w, d, h, M.metal); caixa(w * 0.88, 0.3, h * 0.6, M.preto, 0, -d / 2, h / 2); }
    else if (p.forma === 'pinos') { caixa(w, d, h, M.preto); for (const [x, y] of loc) caixa(0.64, 0.64, 11.5, M.metal, x, y, 2.9); }
    else if (p.forma === 'borne') { caixa(w, d, h, M.verde); for (const [x] of loc) { caixa(3.6, d * 0.35, h * 0.62, M.preto, x, -d / 2 + d * 0.16, h * 0.5); } for (const [x, y] of loc) caixa(1, 1, 4, M.metal, x, y, -1.8); }
    else if (p.forma === 'botao') { caixa(w, d, h * 0.6, M.metal); cil(w * 0.27, h * 0.45, M.preto, 0, 0, h * 0.8); }
    else if (p.forma === 'dip') { caixa(w, d, h, M.azul); caixa(w * 0.42, d * 0.4, 0.2, M.preto, 0, 0, h + 0.02); caixa(w * 0.18, d * 0.36, 0.7, M.branco, -w * 0.1, 0, h + 0.3); }
    else if (p.forma === 'cilindro') cil(w / 2, h, M.metal);
    else caixa(w, d, h, M.preto);
    const env = new T.Group(); env.add(G); env.position.set(p.x, p.y, 0); G.rotation.z = ang;
    if (p.lado === 'base') { env.rotation.x = Math.PI; env.position.z = -this.esp; G.rotation.z = -ang; }
    this.juntar(G);
    env.userData.ref = p.ref; G.traverse((o) => { o.userData.ref = p.ref; }); this.pecas.set(p.ref, { env, p });
    this.nome(p); return env;
  }
  corLed(v) {
    const c = [[/AZUL|BLUE/i, '#4a86ff'], [/VERD|GREEN/i, '#3fd06a'], [/VERM|RED/i, '#ff4a3d'], [/AMAR|YELL/i, '#ffd02e'], [/LARA|ORAN/i, '#ff8a24'], [/BRAN|WHITE/i, '#ffffff']].find((x) => x[0].test(v));
    if (!c) return this.mats.led; return this.mats[c[1]] ??= new T.MeshPhysicalMaterial({ color: c[1], roughness: 0.25, clearcoat: 1, emissive: c[1], emissiveIntensity: 0.25 });
  }
  // ---------- peças de verdade ----------
  corReal([r, g, b]) {
    // metal cinza e dourado do KiCad viram metal de verdade; o resto é plástico
    const M = Math.max(r, g, b), m = Math.min(r, g, b), ouro = r > 195 && r - b > 55 && g > b + 25 && r - g < 60 && g < 215, metal = ouro || (M <= 224 && m >= 150 && M - m <= 22), k = `m${r},${g},${b}`;
    return this.mats[k] ??= new T.MeshStandardMaterial({ color: new T.Color().setRGB(r / 255, g / 255, b / 255, T.SRGBColorSpace), metalness: metal ? 0.85 : 0, roughness: metal ? 0.34 : 0.55, side: T.DoubleSide });
  }
  usarPecas(usos, novos) {
    const mexeu = new Set();
    for (const [id, b] of novos) {
      let q; try { q = deBin(b); } catch { continue; }
      this.geos.set(id, { min: q.min, tam: q.tam, malhas: q.grupos.map((g) => { const o = new T.BufferGeometry(); o.setAttribute('position', new T.BufferAttribute(g.pos, 3)); o.setAttribute('normal', new T.BufferAttribute(g.nor, 3, true)); o.setIndex(new T.BufferAttribute(g.idx, 1)); return [o, this.corReal(g.cor), g.cor]; }) }); mexeu.add(id);
    }
    const G = Math.PI / 180;
    for (const u of usos) {
      if (!u.modelos.some((m) => mexeu.has(m.id))) continue;
      const conj = new T.Group(), cx = new T.Box3(), eu = this.pecas.get(u.ref)?.p, led = eu?.tipo === 'led' && this.corLed(eu.valor);   // no KiCad todo LED é branco
      for (const m of u.modelos) {
        const g = this.geos.get(m.id); if (!g) continue;
        // mesma ordem do KiCad: escala, giro em X, Y e Z (no sentido contrário) e deslocamento
        const M = new T.Matrix4().makeTranslation(...m.d).multiply(new T.Matrix4().makeRotationZ(-m.g[2] * G)).multiply(new T.Matrix4().makeRotationY(-m.g[1] * G)).multiply(new T.Matrix4().makeRotationX(-m.g[0] * G)).multiply(new T.Matrix4().makeScale(...m.e));
        for (const [o, mat, cor] of g.malhas) { const x = new T.Mesh(o, led && Math.min(...cor) > 195 ? led : mat); x.matrixAutoUpdate = false; x.matrix.copy(M); x.userData.ref = u.ref; conj.add(x); }
        cx.union(new T.Box3(new T.Vector3(...g.min), new T.Vector3(...g.min).add(new T.Vector3(...g.tam))).applyMatrix4(M));
      }
      const env = new T.Group(); env.add(conj); env.position.set(u.x, u.y, u.lado === 'base' ? -this.esp : 0); conj.rotation.z = u.rot * G;
      if (u.lado === 'base') { env.rotation.x = Math.PI; conj.rotation.z = -u.rot * G; }
      env.userData.ref = u.ref;
      const velho = this.pecas.get(u.ref), a = u.rot * G, s = u.lado === 'base' ? -1 : 1, mx = (cx.min.x + cx.max.x) / 2, my = s * (cx.min.y + cx.max.y) / 2;
      if (velho) { this.gPecas.remove(velho.env); if (!velho.real) velho.env.traverse((o) => o.geometry?.dispose()); }
      const p = { ...(velho?.p || { ref: u.ref, tipo: 'mecanica', lado: u.lado }), rot: u.rot, w: cx.max.x - cx.min.x, d: cx.max.y - cx.min.y, h: Math.max(cx.max.z, 0.2), x: u.x + mx * Math.cos(a) - my * Math.sin(a), y: u.y + mx * Math.sin(a) + my * Math.cos(a) };
      this.gPecas.add(env); this.pecas.set(u.ref, { env, p, real: true });
      const nome = this.gNomes.children.find((n) => n.userData.ref === u.ref); if (nome) nome.position.set(p.x, p.y, s > 0 ? p.h + 0.4 : -this.esp - p.h - 0.4);
    }
    if (this.foco) this.realcar(this.ultimo); else this.pedir();
  }
  semModelo() { return [...this.pecas.values()].filter((x) => !x.real).length; }
  // junta as caixinhas do mesmo material: placa grande tem milhares de terminais
  juntar(G) {
    const por = new Map(); for (const o of [...G.children]) { o.updateMatrix(); const g = o.geometry.applyMatrix4(o.matrix); if (!por.has(o.material)) por.set(o.material, []); por.get(o.material).push(g); G.remove(o); }
    for (const [m, l] of por) { const g = l.length > 1 ? mergeGeometries(l) : l[0]; G.add(new T.Mesh(g, m)); if (l.length > 1) l.forEach((x) => x.dispose()); }
  }
  passoDe(l) { let m = 9; for (let i = 0; i < Math.min(l.length, 60); i++) for (let j = 0; j < i; j++) { const q = Math.hypot(l[i][0] - l[j][0], l[i][1] - l[j][1]); if (q > 0.05 && q < m) m = q; } return m; }
  texto(t, cor, fundo, larg) {
    const c = document.createElement('canvas'), x = c.getContext('2d'), f = '800 44px Inter'; x.font = f;
    const w = Math.max(larg || 0, x.measureText(t).width + 30); c.width = Math.ceil(w); c.height = 64; x.font = f; x.textAlign = 'center'; x.textBaseline = 'middle';
    if (fundo) { x.fillStyle = fundo; x.beginPath(); x.roundRect(2, 2, c.width - 4, 60, 30); x.fill(); x.lineWidth = 4; x.strokeStyle = '#111416'; x.stroke(); }
    else { x.lineWidth = 11; x.lineJoin = 'round'; x.strokeStyle = '#0d1012'; x.strokeText(t, c.width / 2, 34); }
    x.fillStyle = cor; x.fillText(t, c.width / 2, 34);
    const tx = new T.CanvasTexture(c); tx.colorSpace = T.SRGBColorSpace; return [tx, c.width / 64];
  }
  placaDe(t, cor, fundo, alt) {
    const [map, r] = this.texto(t, cor, fundo), s = new T.Sprite(new T.SpriteMaterial({ map, depthTest: false, sizeAttenuation: false, toneMapped: false }));
    s.scale.set(alt * r, alt, 1); return s;
  }
  nome(p) {
    // placa cheia: só o nome do que ajuda a se localizar
    if (['resistor', 'capacitor', 'led'].includes(p.tipo) || this.dados.pecas.length > 200 && !['micro', 'ci', 'can', 'conector', 'regulador', 'chaveado', 'cristal'].includes(p.tipo)) return;
    if (p.liga === false) return;
    const s = this.placaDe(p.ref, '#ffffff', null, 0.021); s.position.set(p.x, p.y, p.lado === 'topo' ? p.h + 0.4 : -this.esp - p.h - 0.4); s.renderOrder = 5; s.userData.lado = p.lado; s.userData.ref = p.ref; this.gNomes.add(s);
  }
  marcar(itens) {
    const so = itens.filter((i) => i.x != null && i.veredito === 'Ensaio').length > 25 ? ['Corrigir'] : ['Corrigir', 'Recomendação', 'Ensaio'];
    this.itens = itens; this.gMarcas.clear(); const usados = [];
    for (const i of itens) {
      if (i.x == null || !so.includes(i.veredito)) continue;
      const n = usados.filter((u) => u[2] === i.lado && Math.hypot(u[0] - i.x, u[1] - i.y) < 2.6).length; usados.push([i.x, i.y, i.lado]);
      const s = this.placaDe(i.id.slice(1), '#111416', CORES[i.veredito], 0.027), sinal = i.lado === 'base' ? -1 : 1;
      s.position.set(i.x, i.y, i.lado === 'base' ? -this.esp - 3 - n * 3.6 : 4 + n * 3.6); s.renderOrder = 9; s.userData = { item: i.id, lado: i.lado };
      const l = new T.Line(new T.BufferGeometry().setFromPoints([new T.Vector3(i.x, i.y, i.lado === 'base' ? -this.esp : 0), s.position.clone().add(new T.Vector3(0, 0, -sinal))]), new T.LineBasicMaterial({ color: CORES[i.veredito] }));
      l.userData = s.userData; this.gMarcas.add(l, s);
    }
    this.pedir();
  }
  aplicarVer() {
    if (!this.grupo) return;
    // com algo em destaque voltam os blocos simples, que ficam transparentes e deixam ver o cobre
    const reais = this.glb && !this.foco; this.gPecas.visible = this.ver.pecas && !reais; if (this.glb) this.glb.visible = this.ver.pecas && !!reais;
    this.gMarcas.visible = this.ver.marcas && !this.mapa; this.gNomes.visible = this.ver.nomes && this.ver.pecas; this.pedir();
  }
  pintar(cor) {
    this.cor = cor; if (!this.grupo || this.mapa) return; const [a, b, t] = PLACA[cor];
    this.mMask.color.set(a); this.mTrilha.color.set(b); this.mTinta.color.set(t); this.pedir();
  }

  // ---------- câmera, clique e realce ----------
  vista(v, ja) {
    const [w, h] = this.dados.tamanho, asp = this.cam.aspect, tg = Math.tan(this.cam.fov * Math.PI / 360);
    const D = Math.max(h / 2 / tg, w / 2 / tg / asp) * (v === '3d' ? 1.3 : 1.15), o = new T.Vector3(0, 0, 0);
    this.irPara(v === 'cima' ? new T.Vector3(0, -0.01, D) : v === 'baixo' ? new T.Vector3(0, -0.01, -D) : new T.Vector3(-D * 0.28, -D * 0.72, D * 0.74), o, ja);
  }
  focar(x, y, lado, raio = 9, ja) {
    const c = this.dados.centro, a = new T.Vector3(x - c[0], y - c[1], lado === 'base' ? -this.esp : 0), s = lado === 'base' ? -1 : 1;
    const D = raio / Math.tan(this.cam.fov * Math.PI / 360) / Math.min(1, this.cam.aspect) * 1.25;
    this.irPara(a.clone().add(new T.Vector3(-D * 0.12, -D * 0.5, s * D * 0.86)), a, ja);
  }
  clique(e) {
    if (!this.grupo) return;
    const b = this.tela.getBoundingClientRect(), v = new T.Vector2((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2), ray = new T.Raycaster(); ray.setFromCamera(v, this.cam);
    if (this.gMarcas.visible) {
      // os números têm tamanho fixo na tela, então o alvo do clique é medido em pixels
      let m = null; const q = new T.Vector3();
      for (const s of this.gMarcas.children) if (s.isSprite && s.visible) { s.getWorldPosition(q).project(this.cam); const d = Math.hypot((q.x - v.x) * b.width / 2, (q.y - v.y) * b.height / 2); if (d < 16 && (!m || d < m[0])) m = [d, s]; }
      if (m) return this.aoClicar({ item: m[1].userData.item });
    }
    const alvo = [this.corpo, ...this.cobres.filter((m) => m.visible)]; if (this.ver.pecas) alvo.push(...this.gPecas.children);
    for (const h of ray.intersectObjects(alvo, true)) {
      if (h.object.userData.ref) return this.aoClicar({ peca: h.object.userData.ref });
      if (h.object.userData.rede) return this.aoClicar({ rede: h.object.userData.rede });
      if (h.object === this.corpo) break;
    }
    this.aoClicar({});
  }
  realcar({ redes = [], pecas = [], linha = [], id = null, vidro = false, mapa = false, cor = '#ffe14d' } = {}) {
    this.ultimo = { redes, pecas, linha, id, vidro, mapa, cor }; this.so = id;
    for (const o of [...this.gRealce.children]) { if (!o.userData.emprestada) o.geometry.dispose(); o.material.dispose(); this.gRealce.remove(o); }
    const foco = redes.length || pecas.length || this.mapa;
    this.foco = !!foco; if (this.glb) this.aplicarVer();
    for (const { env, p } of this.pecas.values()) {
      const some = foco && (vidro || this.mapa || !pecas.includes(p.ref)); env.visible = true;
      env.traverse((o) => { if (o.isMesh) { o.userData.orig ??= o.material; o.material = some ? (this.mFantasma ??= new T.MeshStandardMaterial({ color: '#9fb0ba', transparent: true, opacity: 0.13, depthWrite: false })) : o.userData.orig; } });
      if (pecas.includes(p.ref)) {
        const m = new T.LineSegments(new T.EdgesGeometry(new T.BoxGeometry(p.w + 0.5, p.d + 0.5, p.h + 0.3)), new T.LineBasicMaterial({ color: cor }));
        m.position.set(p.x, p.y, p.lado === 'topo' ? p.h / 2 + 0.1 : -this.esp - p.h / 2 - 0.1); m.rotation.z = p.rot * Math.PI / 180; this.gRealce.add(m);
      }
    }
    for (const m of this.cobres) {
      if (this.mapa || !redes.includes(m.userData.rede)) continue;
      const o = new T.Mesh(m.geometry, new T.MeshBasicMaterial({ color: m.userData.face === 'base' ? '#4fb6ff' : '#ff9d3b', side: T.DoubleSide, toneMapped: false, transparent: true, opacity: 0.92, ...PUXA(3) }));
      o.position.z = m.position.z + (m.userData.face === 'base' ? -0.02 : 0.02); o.userData.emprestada = true; this.gRealce.add(o);
    }
    const minha = ++this.vezInterno;
    if (!this.mapa && redes.length && redes.length <= 20 && this.dados.camadas > 2 && this.buscarInterno) this.buscarInterno(redes).then((l) => {
      if (minha !== this.vezInterno) return;
      for (const k of l) {
        const o = new T.Mesh(new T.ShapeGeometry(k.polis.map(forma)), new T.MeshBasicMaterial({ color: '#c58bff', side: T.DoubleSide, toneMapped: false, transparent: true, opacity: 0.6, depthTest: false, depthWrite: false }));
        o.position.z = -this.esp * k.ordem / (this.dados.camadas - 1); o.renderOrder = 2; this.gRealce.add(o);
      }
      this.pedir();
    }).catch(() => {});
    if (linha.length > 1) {
      const base = this.dados.cobre.filter((k) => k.face === 'base').map((k) => k.camada), pts = [];
      for (const [x, y, cam] of linha) { const v = new T.Vector3(x, y, base.includes(cam) ? -this.esp - 0.25 : 0.25); if (!pts.length || pts.at(-1).distanceTo(v) > 0.02) pts.push(v); }
      if (pts.length > 1) { const cv = new T.CurvePath(); for (let i = 1; i < pts.length; i++) cv.add(new T.LineCurve3(pts[i - 1], pts[i])); this.gRealce.add(new T.Mesh(new T.TubeGeometry(cv, Math.min(600, pts.length * 14), 0.16, 8), new T.MeshBasicMaterial({ color: '#ffffff', toneMapped: false }))); }
    }
    this.pedir();
  }

  // ---------- mapas: calor, loop, impedância e queda ----------
  corMapa(f) {
    if (f == null) return [0.45, 0.48, 0.5]; const C = [[40, 95, 215], [35, 165, 205], [60, 180, 120], [240, 210, 70], [240, 130, 45], [215, 45, 35]], x = Math.min(1, Math.max(0, f)) * 5, i = Math.min(4, Math.floor(x)), k = x - i;
    const c = new T.Color(); c.setRGB(...[0, 1, 2].map((j) => (C[i][j] * (1 - k) + C[i + 1][j] * k) / 255), T.SRGBColorSpace); return [c.r, c.g, c.b];
  }
  async usarMapa(m) {
    this.limparMapa(); if (!m || !this.grupo) return; const g = this.gMapa = new T.Group(); this.grupo.add(g);
    if (m.imagens) for (const f of ['topo', 'base']) {
      const im = new Image(); im.src = m.imagens[f]; await im.decode(); const t = new T.Texture(im); t.colorSpace = T.SRGBColorSpace; t.needsUpdate = true; const [a, b, c, d] = m.caixa;
      const q = new T.Mesh(new T.PlaneGeometry(c - a, d - b), new T.MeshBasicMaterial({ map: t, transparent: true, side: f === 'topo' ? T.FrontSide : T.BackSide, toneMapped: false, depthWrite: false, ...PUXA(8) }));
      q.position.set((a + c) / 2, (b + d) / 2, f === 'topo' ? 0.1 : -this.esp - 0.1); q.renderOrder = 1; g.add(q);
    }
    if (m.trechos.length) {
      const v = [], co = [], ix = [];
      for (const [x0, y0, x1, y1, w, f, val] of m.trechos) {
        const n = Math.hypot(x1 - x0, y1 - y0) || 1, ux = (y1 - y0) / n * w * 0.7, uy = -(x1 - x0) / n * w * 0.7, ex = (x1 - x0) / n * w * 0.25, ey = (y1 - y0) / n * w * 0.25, z = f === 'topo' ? 0.11 : f === 'base' ? -this.esp - 0.11 : 0.1, b = v.length / 3, c = this.corMapa(val);
        v.push(x0 + ux - ex, y0 + uy - ey, z, x0 - ux - ex, y0 - uy - ey, z, x1 - ux + ex, y1 - uy + ey, z, x1 + ux + ex, y1 + uy + ey, z); for (let i = 0; i < 4; i++) co.push(...c); ix.push(b, b + 1, b + 2, b, b + 2, b + 3);
      }
      const q = new T.BufferGeometry(); q.setAttribute('position', new T.Float32BufferAttribute(v, 3)); q.setAttribute('color', new T.Float32BufferAttribute(co, 3)); q.setIndex(ix);
      const o = new T.Mesh(q, new T.MeshBasicMaterial({ vertexColors: true, side: T.DoubleSide, toneMapped: false, ...PUXA(8) })); o.renderOrder = 1; g.add(o);
    }
    this.mapa = m; this.gMarcas.visible = false; this.fundoEscuro(true); this.realcar();
  }
  // com um mapa ligado a placa fica apagada, para a cor do mapa aparecer
  fundoEscuro(sim) {
    if (sim) { this.mMask.color.set('#0b1218'); this.mTrilha.color.set('#17232d'); this.mTinta.color.set('#6c7a84'); this.mOuro.color.set('#4a4636'); } else { this.mOuro.color.set('#d9b45a'); this.pintar(this.cor); }
    if (this.mFantasma) this.mFantasma.opacity = sim ? 0.2 : 0.13;
  }
  limparMapa() {
    if (this.gMapa) { this.gMapa.traverse((o) => { o.geometry?.dispose(); o.material?.map?.dispose(); o.material?.dispose(); }); this.gMapa.removeFromParent(); }
    this.gMapa = this.mapa = null; if (this.grupo) { this.fundoEscuro(false); this.realcar(); this.aplicarVer(); }
  }
  // ida em laranja, volta em azul e o laço preenchido entre as duas
  laco(c) {
    const s = c.lado === 'base' ? -1 : 1, z = s > 0 ? 0.35 : -this.esp - 0.35, zv = s > 0 ? 0.2 : -this.esp - 0.2, tubo = (p, cor, zz, r) => { const pts = []; for (const [x, y] of p) { const v = new T.Vector3(x, y, zz); if (!pts.length || pts.at(-1).distanceTo(v) > 0.05) pts.push(v); } if (pts.length < 2) return; const cv = new T.CurvePath(); for (let i = 1; i < pts.length; i++) cv.add(new T.LineCurve3(pts[i - 1], pts[i])); const o = new T.Mesh(new T.TubeGeometry(cv, Math.min(900, pts.length * 10), r, 8), new T.MeshBasicMaterial({ color: cor, toneMapped: false, depthTest: false })); o.renderOrder = 4; this.gRealce.add(o); };
    if (c.cheio?.length && c.volta.length > 1) {
      const f = new T.Mesh(new T.ShapeGeometry(c.cheio.map(forma)), new T.MeshBasicMaterial({ color: '#ff5b4a', transparent: true, opacity: 0.45, side: T.DoubleSide, toneMapped: false, depthTest: false, depthWrite: false })); f.position.z = zv; f.renderOrder = 3; this.gRealce.add(f);
    }
    tubo(c.volta, '#46b4ff', zv, 0.2); tubo(c.linha, '#ff9d3b', z, 0.17); this.pedir();
  }
  mostrarCartao(c, ja) {
    this.realcar({ pecas: c.pecas, redes: this.mapa?.nome === 'loop' ? [] : c.redes, vidro: false, mapa: true }); if (this.mapa?.nome === 'loop') this.laco(c); else if (this.mapa?.nome === 'queda' && c.linha.length > 1) this.laco({ ...c, volta: [] });
    if (c.x != null) this.enquadrar(c, ja);
  }

  // ---------- modelo do KiCad e fotos para o PDF ----------
  async usarGlb(bytes) {
    const m = (await new GLTFLoader().parseAsync(bytes, '')).scene;
    const raiz = new T.Group(); raiz.add(m); m.rotation.x = Math.PI / 2; m.scale.setScalar(1000); raiz.updateMatrixWorld(true);
    // a chapa da placa é a malha mais larga com espessura de placa; ela serve de régua para alinhar
    let chapa = null; const b = new T.Box3(), t = new T.Vector3();
    m.traverse((o) => { if (o.isMesh) { b.setFromObject(o); b.getSize(t); const a = t.x * t.y; if (t.z < 5 && (!chapa || a > chapa.a)) chapa = { a, o, b: b.clone(), t: t.clone() }; } });
    const [w, h] = this.dados.tamanho;
    if (!chapa || Math.abs(chapa.t.x - w) > w * 0.06 + 1 || Math.abs(chapa.t.y - h) > h * 0.06 + 1) throw new Error('Esse modelo não tem o tamanho desta placa. Confira se é o .glb do mesmo projeto.');
    const c = chapa.b.getCenter(new T.Vector3()); raiz.position.set(this.dados.centro[0] - c.x, this.dados.centro[1] - c.y, -chapa.b.max.z); chapa.o.visible = false;
    if (this.glb) this.grupo.remove(this.glb); this.glb = raiz; this.grupo.add(raiz); this.aplicarVer();
  }
  foto(w, h, preparar) {
    const tam = this.r.getSize(new T.Vector2()), pr = this.r.getPixelRatio(), pos = this.cam.position.clone(), al = this.ctl.target.clone(), asp = this.cam.aspect;
    this.voo = null; this.r.setPixelRatio(1); this.r.setSize(w, h, false); this.cam.aspect = w / h; this.cam.updateProjectionMatrix();
    preparar(); this.cena.background = new T.Color('#eef1f2'); this.ctl.update(); this.pintarQuadro(); const u = this.tela.toDataURL('image/jpeg', 0.88);
    this.cena.background = null; this.r.setPixelRatio(pr); this.r.setSize(tam.x, tam.y, false); this.cam.aspect = asp; this.cam.updateProjectionMatrix(); this.cam.position.copy(pos); this.ctl.target.copy(al); this.ctl.update();
    return u;
  }
  async fotos(itens, mapas = []) {
    const atual = this.mapa; this.limparMapa(); const g = { ...this.ver }, s = {}; this.realcar(); this.ver = { pecas: true, marcas: false, nomes: false }; this.aplicarVer();
    s.geral = this.foto(1500, 940, () => this.vista('3d', true));
    this.ver.nomes = true; this.aplicarVer();
    for (const i of itens) s[i.id] = this.foto(760, 480, () => { this.realcar({ redes: i.redes, pecas: i.pecas, linha: i.linha, vidro: ['retorno', 'largura'].includes(i.regra) }); this.enquadrar(i, true); });
    // os mapas entram com a vista de cima inteira e os piores casos de perto
    const antes = atual;
    for (const m of mapas) {
      this.ver.nomes = true; await this.usarMapa(m); s['mapa:' + m.nome] = this.foto(1500, 900, () => { this.realcar(); this.vista(m.nome === 'calor' ? '3d' : 'cima', true); });
      if (m.nome === 'loop') for (const [i, c] of m.cartoes.filter((c) => c.volta.length > 1).slice(0, 4).entries()) s['laco:' + i] = this.foto(760, 480, () => this.mostrarCartao(c, true));
    }
    if (antes) await this.usarMapa(antes); else this.limparMapa();
    this.realcar(); this.ver = g; this.aplicarVer(); return s;
  }
  // mostra a rede inteira quando ela está fora da tela; se já aparece, a câmera fica onde está
  mostrarRede(rede) {
    if (!this.grupo) return; const b = new T.Box3(), t = new T.Vector3(), c = new T.Vector3(), lados = {}; for (const m of this.cobres) if (m.userData.rede === rede) { m.geometry.computeBoundingBox(); b.union(m.geometry.boundingBox); lados[m.userData.face] = (lados[m.userData.face] || 0) + m.geometry.index?.count; }
    if (b.isEmpty()) return; b.getSize(t); b.getCenter(c); const lado = (lados.base || 0) > 3 * (lados.topo || 0) ? 'base' : 'topo', q = new T.Vector3(), o = this.dados.centro; this.cam.updateMatrixWorld();
    const visto = (this.cam.position.z >= -this.esp / 2 ? 'topo' : 'base') === lado && [[b.min.x, b.min.y], [b.max.x, b.min.y], [b.min.x, b.max.y], [b.max.x, b.max.y]].every(([x, y]) => { q.set(x - o[0], y - o[1], 0).project(this.cam); return Math.abs(q.x) < .97 && Math.abs(q.y) < .97; });
    if (!visto) this.focar(c.x, c.y, lado, Math.max(7, Math.hypot(t.x, t.y) * .62));
  }
  enquadrar(i, ja) {
    if (i.x == null) return; let r = 7, x = i.x, y = i.y; const l = i.linha || [];
    if (l.length > 1) { const xs = l.map((p) => p[0]), ys = l.map((p) => p[1]); x = (Math.min(...xs) + Math.max(...xs)) / 2; y = (Math.min(...ys) + Math.max(...ys)) / 2; r = Math.max(6, Math.hypot(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) * 0.7); }
    this.focar(x, y, i.lado, r, ja);
  }
}
