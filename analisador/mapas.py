"""Os quatro mapas da placa: calor, loop e retorno, impedância e queda de tensão.

São contas de engenharia feitas com o cobre de verdade da placa, não um simulador de campo completo:
- calor: condução pelo cobre e pelo FR4 em toda a placa, perdendo para o ar dos dois lados;
- queda de tensão: rede de resistências do cobre, camada por camada, com vias;
- loop: caminho de volta pelo GND mais perto da trilha, área do laço e indutância;
- impedância: fórmulas de microstrip, coplanar com plano e stripline.
"""
from __future__ import annotations

import base64
import io
import math
import re
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.ops import polygonize, unary_union

from . import nucleo
from .checagens import ATENCAO, NAO_AVALIADO, OK, Contexto, _conector_interno, amp, classe_do_sinal, maiuscula, num
from .geometria import JUNTOS, poligonos
from .idioma import T, junta, pt
from .pecas import ATIVOS, eh_gnd, queda_led

K_COBRE, K_FR4 = 385.0, 0.3          # W/m·K
H_AR = 10.0                          # W/m²·K por lado: ar parado, convecção mais radiação
RHO = 1.72e-8                        # Ω·m, cobre a 20 °C
MU0, C0 = 4e-7 * math.pi, 2.998e8
NOMES = {"calor": "Mapa térmico", "loop": "Laços de corrente", "impedancia": "Impedância", "queda": "Queda de tensão"}
QUEDA_BOA = 3.0                      # %, regra prática
_CORES = np.array([(40, 95, 215), (35, 165, 205), (60, 180, 120), (240, 210, 70), (240, 130, 45), (215, 45, 35)], float)


def cor(f):
    """0 a 1 -> azul, verde, amarelo, laranja, vermelho."""
    f = np.clip(np.nan_to_num(np.asarray(f, float)), 0, 1) * (len(_CORES) - 1)
    i = np.minimum(f.astype(int), len(_CORES) - 2)
    k = (f - i)[..., None]
    return (_CORES[i] * (1 - k) + _CORES[i + 1] * k).astype(np.uint8)


class Grade:
    def __init__(self, x0, y0, x1, y1, passo):
        self.x0, self.y0, self.p = x0, y0, passo
        self.nx, self.ny = max(2, math.ceil((x1 - x0) / passo)), max(2, math.ceil((y1 - y0) / passo))

    def cobertura(self, area):
        """Fração exata de cada célula coberta pela área. A linha 0 é o y menor."""
        return nucleo.cobertura(area, self.x0, self.y0, self.p, self.nx, self.ny)

    def divisas(self, area):
        """Fração de cobre em cada divisa entre células vizinhas."""
        return nucleo.divisas(area, self.x0, self.y0, self.p, self.nx, self.ny)

    def celula(self, x, y):
        return min(max(int((y - self.y0) / self.p), 0), self.ny - 1), min(max(int((x - self.x0) / self.p), 0), self.nx - 1)

    @property
    def caixa(self):
        return [self.x0, self.y0, self.x0 + self.nx * self.p, self.y0 + self.ny * self.p]


def _ligacoes(v, h, viva=None):
    """Vizinhos da grade (a, b, condutância), a partir da condutância de cada divisa: entre colunas e entre linhas."""
    ids = np.arange(h.shape[1] * v.shape[0]).reshape(v.shape[0], h.shape[1])
    pares = []
    for g, a, b in ((v, np.s_[:, :-1], np.s_[:, 1:]), (h, np.s_[:-1, :], np.s_[1:, :])):
        m = g > 0
        if viva is not None:
            m &= viva[a] & viva[b]
        pares.append((ids[a][m], ids[b][m], g[m]))
    return tuple(np.concatenate(x) for x in zip(*pares))


def _png(rgba):
    b = io.BytesIO()
    Image.fromarray(rgba[::-1], "RGBA").save(b, "PNG", compress_level=4)       # na imagem, y cresce para baixo
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def _limites(placa):
    xs, ys = [x for x, _ in placa.contorno], [y for _, y in placa.contorno]
    return min(xs), min(ys), max(xs), max(ys)


def _face(ctx, camada):
    c = [x.nome for x in ctx.placa.cobres]
    return "topo" if camada == c[0] else "base" if camada == c[-1] else "dentro"


# ------------------------------------------------------------------ calor

def potencias(ctx):
    """{ref: (watts, de onde vem)}, tudo no máximo ao mesmo tempo, e o que ficou de fora."""
    w, faltam = {}, []

    def soma(ref, p, t):
        if p > 0:
            a = w.get(ref)
            w[ref] = (a[0] + p, junta("; ", [a[1], t]) if t not in a[1] else a[1]) if a else (p, t)

    for rede in sorted(ctx.cat.alimentacao):
        if rede in ctx.cat.origem_alim:
            continue
        t = ctx.tensao(rede)
        linhas, f = ctx.consumos(rede)
        faltam += [x for x in f if x not in faltam]
        for x in linhas if t else ():
            ref, v = x["ref"], abs(t[0])
            if "alimenta a rede" in pt(x["texto"]):
                continue
            if x.get("leds"):
                for d in x["leds"]:
                    soma(d, queda_led(ctx.placa.pecas[d].valor) * x["a"], T("{0} no LED", amp(x['a'])))
                for r, ohm in x["resistores"].items():
                    soma(r, ohm * x["a"] ** 2, T("{0} no resistor", amp(x['a'])))
            else:
                soma(ref, v * x["a"], T("{0} V × {1}", num(v, 2), amp(x['a']) if x['a'] >= 1e-3 else T("menos de 1 mA")))
    for ref in ctx.cat.refs("regulador"):
        ent, sai = ctx.lados_regulador(ref)
        ve, vs, i = ctx.tensao(ent) if ent else None, ctx.tensao(sai) if sai else None, ctx.corrente(sai) if sai else None
        if ve and vs and i and i[1] != "suposto":
            soma(ref, (ve[0] - vs[0]) * i[0], T("({0} V - {1} V) × {2}", num(ve[0], 2), num(vs[0], 2), amp(i[0])))
        else:
            faltam.append(T("regulador {0}", ref))
    for r in ctx.cat.refs("chaveado"):
        q = ctx.claude.get("conversores", {}).get(r)
        ts, i = (ctx.tensao(q["saida"]), ctx.corrente(q["saida"])) if q else (None, None)
        if ts and i and i[1] != "suposto":
            p = abs(ts[0]) * i[0]
            soma(r, p * (1 / q["eficiencia"] - 1), T("Perda de conversão de {0} W com rendimento de {1} %", num(p, 2), num(q['eficiencia'] * 100, 0)))
        else:
            faltam.append(T("conversor {0}", r))
    return w, list(dict.fromkeys(faltam))


def calor(ctx):
    pl, geo = ctx.placa, ctx.geo
    x0, y0, x1, y1 = _limites(pl)
    g = Grade(x0, y0, x1, y1, max(0.4, math.sqrt((x1 - x0) * (y1 - y0) / 30000)))
    base = Polygon(pl.contorno).buffer(0)
    for r in pl.recortes:
        base = base.difference(Polygon(r).buffer(0))
    dentro = g.cobertura(base)
    v, h = (K_FR4 * pl.espessura * 1e-3 * q for q in g.divisas(base))
    for c in pl.cobres:
        dv, dh = g.divisas([a for (cam, _), a in geo.cobre.items() if cam == c.nome])
        k = K_COBRE * ctx.cobre_mm(c.nome) * 1e-3
        v, h = v + k * dv, h + k * dh
    w, faltam = potencias(ctx)
    fonte, onde = np.zeros_like(dentro), {}
    for ref, (p, _) in w.items():
        q = [a for d in pl.pads_de(ref) for a in d.contorno]
        if not q:
            continue
        i0, j0 = g.celula(min(a for a, _ in q), min(b for _, b in q))
        i1, j1 = g.celula(max(a for a, _ in q), max(b for _, b in q))
        s = np.s_[i0:i1 + 1, j0:j1 + 1]
        m = dentro[s] > 0
        if m.any():
            fonte[s] += p * m / m.sum()
            onde[ref] = s
    a, b, cond = _ligacoes(v, h, dentro > 0)
    perda = (2 * H_AR * (g.p * 1e-3) ** 2 * dentro).ravel()
    dt = nucleo.resolver(dentro.size, a, b, cond, perda, fonte.ravel()).reshape(dentro.shape)
    t = np.where(dentro > 0, dt + ctx.ambiente, np.nan)
    total = sum(w[r][0] for r in onde)
    pico = float(np.nanmax(t)) if total else ctx.ambiente
    # a escala começa no ponto mais frio da placa: assim dá para ver de onde sai o calor
    frio = float(np.nanmin(t))
    faixa = max(pico - frio, 3.0)
    f = (t - frio) / faixa
    rgba = np.dstack([cor(f), (np.where(dentro > 0, 190 + 50 * np.clip(np.nan_to_num(f), 0, 1), 0) * np.minimum(dentro * 1.0, 1)).astype(np.uint8)])
    cartoes = []
    quentes = sorted(onde, key=lambda r: -float(np.nanmax(t[onde[r]])))
    for ref in sorted(quentes, key=lambda r: -w[r][0])[:12]:
        tb, p = float(np.nanmax(t[onde[ref]])), w[ref][0]
        pc = pl.pecas[ref]
        junta = ""
        th = ctx.dado_peca(ref, "theta")
        if th and ctx.cat.tipo[ref] == "regulador":
            junta = T(" Temperatura de junção calculada: {0} °C.", num(ctx.ambiente + p * th[0], 0))
        cartoes.append(dict(id=ref, titulo=f"{ref} · {pc.valor}" if pc.valor else ref, valor=T("{0} mW · Placa a {1} °C", num(p * 1000, 0), num(tb, 0)), veredito=ATENCAO if tb > 85 else OK,
                            texto=T("Potência dissipada: {0}. A placa sob o componente opera {1} °C acima do ambiente.{2}", w[ref][1], num(tb - ctx.ambiente, 0), junta),
                            conserto=T("Ampliar a área de cobre e o número de vias térmicas junto ao componente ou reduzir a potência dissipada.") if tb > 85 else "", pecas=[ref], redes=[], linha=[], volta=[], x=pc.x, y=pc.y, lado=pc.lado))
    i, j = np.unravel_index(int(np.nanargmax(np.nan_to_num(t, nan=-1e9))), t.shape)
    resumo = (T("Temperatura máxima da placa: {0} °C, junto ao {1}. Potência total dissipada: {2} W.", num(pico, 0), quentes[0], num(total, 2)) if quentes else T("Não há consumo determinado para o cálculo térmico."))
    return dict(resumo=resumo, imagens=dict(topo=_png(rgba), base=_png(rgba)), caixa=g.caixa, trechos=[], cartoes=cartoes, legenda=dict(min=T("{0} °C", num(frio, 0)), max=T("{0} °C", num(frio + faixa, 0)), titulo=T("Temperatura da placa")),
                pico=dict(x=x0 + (j + .5) * g.p, y=y0 + (i + .5) * g.p, t=pico), total=total, faltam=faltam,
                nota=(T("Condições: consumo máximo simultâneo, convecção natural a {0} °C, sem gabinete ({1} W/m²·K por face). Os valores correspondem à superfície da placa.", num(ctx.ambiente, 0), num(H_AR, 0))
                      + (T(" Não incluídos: ") + ", ".join(faltam[:6]) + "." if faltam else "")))


# ------------------------------------------------------------------ queda de tensão

def _origem_e_cargas(ctx, rede):
    """(peças de onde a energia vem, {peça: ampères})"""
    ori = {r for r, _ in ctx.cat.vizinhos(rede, "regulador") if ctx.lados_regulador(r)[1] == rede}
    if not ori:
        cons = {r for r, _ in ctx.cat.vizinhos(rede, "conector") if not _conector_interno(ctx.placa.pecas[r])}
        ori = cons or {r for r, _ in ctx.cat.vizinhos(rede, "fusivel", "indutor", "chaveado")}
    na_rede = {r for r, _ in ctx.cat.na_rede.get(rede, [])}
    micro = next((r for r, _ in ctx.cat.vizinhos(rede, "micro")), None)
    cargas = {}
    for x in ctx.consumos(rede)[0]:
        ref = x["ref"]
        if ref not in na_rede:
            m = re.match(r"LED com (\S+)", pt(x["texto"]))
            ref = m.group(1) if m and m.group(1) in na_rede else micro      # LED aceso por um pino: a corrente entra pelo micro
        if ref and ref not in ori:
            cargas[ref] = cargas.get(ref, 0) + x["a"]
    return ori, cargas


def _queda_da_rede(ctx, rede):
    """(grade, camadas, volts perdidos por quadradinho, {peça: volts}) ou None"""
    pl = ctx.placa
    ori, cargas = _origem_e_cargas(ctx, rede)
    cams = [c.nome for c in pl.cobres if (c.nome, rede) in ctx.geo.cobre]
    if not ori or not cargas or not cams:
        return None
    areas = [ctx.geo.cobre[c, rede] for c in cams]
    b = [f(x) for f, x in zip((min, min, max, max), zip(*(a.bounds for a in areas if not a.is_empty)))]
    total = sum(a.area for a in areas)
    g = Grade(b[0] - .1, b[1] - .1, b[2] + .1, b[3] + .1, max(0.1, math.sqrt(total / 45000), math.sqrt((b[2] - b[0]) * (b[3] - b[1]) / 1.5e6)))
    cob = np.stack([g.cobertura(a) for a in areas])
    vivos = cob > 0
    ids = np.full(cob.shape, -1)
    ids[vivos] = np.arange(vivos.sum())
    A, B, G = [], [], []
    for k in range(len(cams)):
        s = ctx.cobre_mm(cams[k]) * 1e-3 / RHO
        a, c, cond = _ligacoes(*(s * q for q in g.divisas(areas[k])), vivos[k])
        m = ids[k].ravel()
        A.append(m[a])
        B.append(m[c])
        G.append(cond)
    # vias e pinos passantes: tubo de cobre de 20 µm entre as camadas
    furos = {}
    for d in pl.pads_da(rede):
        if d.camada in cams:
            furos.setdefault((round(d.x, 2), round(d.y, 2)), (d, set()))[1].add(cams.index(d.camada))
    diam = {(round(f.x, 2), round(f.y, 2)): f.diametro for f in pl.furos if f.tipo != "NONPLATED"}
    for xy, (d, ks) in furos.items():
        ks = sorted(ks)
        i, j = g.celula(*xy)
        for u, v in zip(ks, ks[1:]):
            p, q = _perto(ids[u], i, j), _perto(ids[v], i, j)
            if p >= 0 and q >= 0 and xy in diam:
                A.append([p])
                B.append([q])
                G.append([math.pi * diam[xy] * 1e-3 * 20e-6 / (RHO * pl.espessura * 1e-3 * (v - u) / max(len(pl.cobres) - 1, 1))])
    a, b2, cond = np.concatenate(A).astype(int), np.concatenate(B).astype(int), np.concatenate(G).astype(float)
    n = int(vivos.sum())

    def nos(ref):
        s = set()
        for d in pl.pads_de(ref):
            if d.rede == rede and d.camada in cams:
                k = cams.index(d.camada)
                # só a janela do pad: varrer a grade inteira a cada pad custa caro em rede grande
                (i0, j0), (i1, j1) = g.celula(min(x for x, _ in d.contorno), min(y for _, y in d.contorno)), g.celula(max(x for x, _ in d.contorno), max(y for _, y in d.contorno))
                m = nucleo.cobertura(Polygon(d.contorno).buffer(0), g.x0 + j0 * g.p, g.y0 + i0 * g.p, g.p, j1 - j0 + 1, i1 - i0 + 1) > 0.5
                w = np.s_[i0:i1 + 1, j0:j1 + 1]
                achou = ids[k][w][m & vivos[k][w]]
                s |= set(achou.tolist()) if len(achou) else {_perto(ids[k], *g.celula(d.x, d.y))}
        return [x for x in s if x >= 0]

    preso, fonte = np.zeros(n), np.zeros(n)
    for r in ori:
        preso[nos(r)] = 1.0
    # só entra na conta o cobre ligado à origem
    alcance = nucleo.alcance(n, a, b2, np.flatnonzero(preso))
    pontos = {}
    for r, i in cargas.items():
        q = [x for x in nos(r) if alcance[x]]
        if q:
            np.add.at(fonte, q, i / len(q))
            pontos[r] = q
    if not pontos:
        return None
    grande = cond.max() * 1e4
    livre = np.where(alcance, 0.0, 1.0)
    v = nucleo.resolver(n, a, b2, cond, preso * grande + livre, fonte, 1e-7, 12000)
    mapa = np.full(cob.shape, np.nan)
    mapa[vivos] = np.where(alcance, v, np.nan)
    return g, cams, mapa, {r: float(np.mean(v[q])) for r, q in pontos.items()}, ori, cargas


def _perto(ids, i, j):
    for r in range(4):
        s = ids[max(i - r, 0):i + r + 1, max(j - r, 0):j + r + 1]
        if (s >= 0).any():
            return int(s[s >= 0][0])
    return -1


def queda(ctx):
    x0, y0, x1, y1 = _limites(ctx.placa)
    g = Grade(x0, y0, x1, y1, max(0.12, math.sqrt((x1 - x0) * (y1 - y0) / 500000)))
    nomes = [c.nome for c in ctx.placa.cobres]
    camadas = {n: np.full((g.ny, g.nx), np.nan) for n in nomes}
    cartoes, faltam = [], []
    redes = sorted(ctx.cat.alimentacao)
    ctx.geo.cobre      # noqa: B018 - pronto antes de dividir o trabalho
    with ThreadPoolExecutor(JUNTOS) as ex:
        feitas = dict(zip(redes, ex.map(lambda r: _queda_da_rede(ctx, r) if ctx.tensao(r) and r not in ctx.cat.origem_alim else None, redes)))
    for rede in redes:
        t, r = ctx.tensao(rede), feitas[rede]
        if not r:
            if t is None or rede not in ctx.cat.origem_alim and ctx.geo.comprimento(rede):
                faltam.append(rede)
            continue
        q, cams, mapa, por, ori, cargas = r
        jj = np.clip(((x0 + (np.arange(g.nx) + .5) * g.p - q.x0) / q.p).astype(int), -1, q.nx)
        ii = np.clip(((y0 + (np.arange(g.ny) + .5) * g.p - q.y0) / q.p).astype(int), -1, q.ny)
        mj, mi = np.flatnonzero((jj >= 0) & (jj < q.nx)), np.flatnonzero((ii >= 0) & (ii < q.ny))
        for k, n in enumerate(cams):
            v = mapa[k][np.ix_(ii[mi], jj[mj])] / abs(t[0]) * 100
            alvo = camadas[n][np.ix_(mi, mj)]
            camadas[n][np.ix_(mi, mj)] = np.where(np.isnan(v), alvo, v)
        pior = max(por, key=por.get)
        pct = por[pior] / abs(t[0]) * 100
        linha = ctx.geo.rota(rede, [d for o in ori for d in ctx.placa.pads_de(o) if d.rede == rede], [d for d in ctx.placa.pads_de(pior) if d.rede == rede])
        falta = ctx.consumos(rede)[1]
        pc = ctx.placa.pecas[pior]
        ordem = sorted(por, key=por.get, reverse=True)[:6]
        cartoes.append(dict(id=rede, titulo=T("Rede {0}", rede), valor=T("{0} mV até o {1} ({2} %)", num(por[pior] * 1000, 1), pior, num(pct, 2)), pct=pct, veredito=ATENCAO if pct > QUEDA_BOA else NAO_AVALIADO if falta else OK,
                            texto=(T("Tensão de {0} V na origem ({1}) e {2} V no {3}. Com consumo máximo: ", num(abs(t[0]), 2), ', '.join(sorted(ori)), num(abs(t[0]) - por[pior], 3), pior)
                                   + "; ".join(T("{0} {1}, queda de {2} mV", r2, amp(cargas[r2]) if cargas[r2] >= 1e-3 else T("menos de 1 mA"), num(por[r2] * 1000, 1)) for r2 in ordem) + "." + ""),
                            conserto=T("Alargar a trilha até o {0} ou distribuir a rede por plano de cobre.", pior) if pct > QUEDA_BOA else "", pecas=[pior, *sorted(ori)], redes=[rede], linha=linha.pontos if linha else [], volta=[], x=pc.x, y=pc.y, lado=pc.lado))
    cartoes.sort(key=lambda c: -c["pct"])
    maior = max([float(np.nanmax(v)) for v in camadas.values() if not np.isnan(v).all()] or [0])
    faixa = max(maior, 0.05)

    def imagem(ordem):
        v = np.full((g.ny, g.nx), np.nan)
        for n in ordem:
            v = np.where(np.isnan(v), camadas[n], v)
        return _png(np.dstack([cor(v / faixa), np.where(np.isnan(v), 0, 245).astype(np.uint8)]))
    return dict(resumo=(T("Maior queda: {0}, na rede {1}.", cartoes[0]['valor'], cartoes[0]['id']) if cartoes else T("Não há rede de alimentação com consumo determinado.")), imagens=dict(topo=imagem(nomes), base=imagem(nomes[::-1])), caixa=g.caixa, trechos=[], cartoes=cartoes,
                legenda=dict(min="0 %", max=T("{0} %", num(faixa, 2)), titulo=T("Queda de tensão")), faltam=faltam,
                nota=T("Condições: resistividade do cobre a 20 °C, metalização das vias de 20 µm, critério de projeto de {0} %. A queda no retorno pelo GND não está incluída.", num(QUEDA_BOA, 0)) + (T(" Redes sem corrente determinada: {0}.", ', '.join(faltam[:6])) if faltam else ""))


# ------------------------------------------------------------------ impedância

def _K(k):
    """Integral elíptica completa, pela média aritmético-geométrica."""
    a, b = 1.0, math.sqrt(max(1 - k * k, 1e-18))
    for _ in range(30):
        a, b = (a + b) / 2, math.sqrt(a * b)
    return math.pi / 2 / a


def _razao(k):
    return _K(k) / _K(math.sqrt(max(1 - k * k, 1e-18)))


def z_microstrip(w, h, er):
    """Hammerstad: trilha em cima de um plano. (Ω, εr efetivo)"""
    u = w / h
    ef = (er + 1) / 2 + (er - 1) / 2 * ((1 + 12 / u) ** -0.5 + (0.04 * (1 - u) ** 2 if u < 1 else 0))
    z = 60 / math.sqrt(ef) * math.log(8 / u + u / 4) if u <= 1 else 120 * math.pi / math.sqrt(ef) / (u + 1.393 + 0.667 * math.log(u + 1.444))
    return z, ef


def z_coplanar(w, folga, h, er):
    """Trilha com GND dos dois lados e plano embaixo (h) ou sem plano (h None)."""
    k = w / (w + 2 * folga)
    r1 = _razao(k)
    if h is None:
        ef = (1 + er) / 2
        return 30 * math.pi / math.sqrt(ef) / r1, ef
    r3 = _razao(math.tanh(math.pi * w / 4 / h) / math.tanh(math.pi * (w + 2 * folga) / 4 / h))
    ef = (r1 + er * r3) / (r1 + r3)
    return 60 * math.pi / math.sqrt(ef) / (r1 + r3), ef


def z_stripline(w, h1, h2, t, er):
    """Trilha entre dois planos (fórmula da IPC-2141, usando o plano mais próximo)."""
    a, b = min(h1, h2), max(h1, h2)
    return max(80 / math.sqrt(er) * math.log(1.9 * (2 * a + t) / (0.8 * w + t)) * (1 - a / (4 * (a + b + t))), 5.0), er


class _Vizinhanca:
    """Onde está o GND em volta de um ponto da trilha."""

    def __init__(self, ctx):
        self.ctx, self.pl = ctx, ctx.placa
        self.nomes = [c.nome for c in self.pl.camadas]
        self.cobres = [c.nome for c in self.pl.cobres]

    def distancia(self, a, b):
        i, j = sorted((self.nomes.index(a), self.nomes.index(b)))
        iso = [c for c in self.pl.camadas[i + 1:j] if c.tipo == "isolante"]
        h = sum(c.espessura or 0 for c in iso) or 0.2
        er = sum((c.er or 4.5) * (c.espessura or 0) for c in iso) / h if h and any(c.espessura for c in iso) else 4.5
        return h, er or 4.5

    def ver(self, camada, x, y, w):
        """(folga lateral ou None, [(altura, εr) dos planos vizinhos com cobre ali])"""
        planos = []
        for v in self.ctx.geo.vizinhas(camada):
            if v in self.ctx.geo.gnd and self.ctx.geo.chao(v).distancia(x, y, 0.02) is not None:
                planos.append(self.distancia(camada, v))
        lado = self.ctx.geo.chao(camada).distancia(x, y, 2 + w / 2)
        return None if lado is None else max(lado - w / 2, 0.05), planos

    def z(self, camada, x, y, w):
        folga, planos = self.ver(camada, x, y, w)
        if len(planos) == 2:
            (a, e1), (b, e2) = planos
            z = z_stripline(w, a, b, self.ctx.cobre_mm(camada), (e1 + e2) / 2)
            return (*z, T("stripline, entre dois planos"))
        if planos:
            h, er = planos[0]
            if folga is not None and folga < 3 * h:
                # GND ao lado só pode baixar a impedância
                return (*min(z_coplanar(w, folga, h, er), z_microstrip(w, h, er)), T("coplanar com plano de GND"))
            return (*z_microstrip(w, h, er), T("microstrip, com plano de GND"))
        if folga is not None:
            er = next((c.er for c in self.pl.camadas if c.tipo == "isolante" and c.er), 4.5)
            return (*z_coplanar(w, folga, None, er), T("coplanar, sem plano de GND"))
        return None


_PARES = [(re.compile(r"(D|USB_D|USB_?D|DATA)\+$|DP$|D_P$", re.I), "usb"), (re.compile(r"CAN_?H$|CANH", re.I), "can"), (re.compile(r"(_P|\+)$", re.I), "outro")]
_ALVO = {"usb": (90, 100.0, "USB 2.0"), "can": (120, 1000.0, "ISO 11898-2")}


def _pares(redes):
    """Pares diferenciais pelo nome: DP/DM, CANH/CANL, _P/_N, +/-."""
    saida, usados = [], set()
    troca = [("DP", "DM"), ("D_P", "D_N"), ("CANH", "CANL"), ("CAN_H", "CAN_L"), ("_P", "_N"), ("+", "-")]
    for a in redes:
        for p, m in troca:
            i = a.upper().rfind(p)
            b = a[:i] + m + a[i + len(p):] if i >= 0 else None
            acha = next((r for r in redes if b and r.upper() == b.upper() and r != a), None)
            if acha and not usados & {a, acha}:
                usados |= {a, acha}
                tp = "can" if "CAN" in p else "usb" if "USB" in a.upper() or p in ("DP", "D_P") or re.search(r"D\+", a) else "outro"
                saida.append((a, acha, tp))
                break
    return saida


def _sinais(ctx):
    return [r for r in ctx.placa.redes if not eh_gnd(r) and r not in ctx.cat.alimentacao and ctx.geo.comprimento(r) > 0]


def impedancia(ctx):
    viz, trechos, cartoes = _Vizinhanca(ctx), [], []
    redes = _sinais(ctx)
    peso = {"rapido": 0, "cristal": 2, "comum": 1, "lento": 3}
    classe = {r: classe_do_sinal(ctx, r) for r in redes}
    redes.sort(key=lambda r: (peso[classe[r]], -ctx.geo.comprimento(r)))
    med, tipos = {}, {}
    orcamento = 6000
    for r in redes:
        s = soma = sem = 0.0
        cont, ef_s = {}, 0.0
        for t in ctx.placa.trilhas_de(r):
            c = math.hypot(t.x2 - t.x1, t.y2 - t.y1)
            if c < 0.02 or orcamento <= 0:
                continue
            n = max(1, min(40, round(c / 1.5)))
            for i in range(n):
                orcamento -= 1
                f0, f1, fm = i / n, (i + 1) / n, (i + .5) / n
                z = viz.z(t.camada, t.x1 + (t.x2 - t.x1) * fm, t.y1 + (t.y2 - t.y1) * fm, t.largura)
                v = min(z[0], 300) if z else None
                trechos.append([*(round(q, 3) for q in (t.x1 + (t.x2 - t.x1) * f0, t.y1 + (t.y2 - t.y1) * f0, t.x1 + (t.x2 - t.x1) * f1, t.y1 + (t.y2 - t.y1) * f1, t.largura)), _face(ctx, t.camada), v, r])
                if z:
                    s += v * c / n
                    ef_s += z[1] * c / n
                    soma += c / n
                    cont[z[2]] = cont.get(z[2], 0) + c / n
                else:
                    sem += c / n
        if soma:
            med[r], tipos[r] = (s / soma, ef_s / soma, sem), max(cont, key=cont.get)
    em_par = set()
    for a, b, tp in _pares([r for r in redes if r in med]):
        em_par |= {a, b}
        la, lb = (unary_union([ctx.geo._linha(t) for t in ctx.placa.trilhas_de(r)]) for r in (a, b))
        amostras = [la.interpolate(f, normalized=True) if la.geom_type == "LineString" else None for f in (.3, .5, .7)] if la.geom_type == "LineString" else [Point((t.x1 + t.x2) / 2, (t.y1 + t.y2) / 2) for t in ctx.placa.trilhas_de(a)]
        w = ctx.placa.trilhas_de(a)[0].largura
        d = sorted(lb.distance(p) for p in amostras)[len(amostras) // 2]
        h = viz.distancia(ctx.placa.trilhas_de(a)[0].camada, (ctx.geo.vizinhas(ctx.placa.trilhas_de(a)[0].camada) or [ctx.placa.trilhas_de(a)[0].camada])[0])[0]
        z0 = (med[a][0] + med[b][0]) / 2
        zd = 2 * z0 * (1 - 0.48 * math.exp(-0.96 * max(d - w, 0.05) / h))
        comp = max(ctx.geo.comprimento(a), ctx.geo.comprimento(b))
        alvo, critico, porque = _ALVO.get(tp, (100, 25.0, T("valor usual para par diferencial")))
        perto, curto = abs(zd - alvo) <= 0.25 * alvo, comp < critico
        fora = T("O valor difere do nominal, mas o comprimento de {0} mm é inferior ao comprimento crítico do sinal, e o efeito da reflexão é desprezível.", num(comp, 0)) if curto else T("Com {0} mm de trilha, o descasamento provoca reflexão.", num(comp, 0))
        cartoes.append(dict(id=f"{a}|{b}", titulo=T("Par {0} e {1}", a, b), valor=T("{0} Ω diferencial ({1} Ω por trilha)", num(zd, 0), num(z0, 0)), veredito=OK if perto or curto else ATENCAO,
                            texto=T("Valor nominal: {0} Ω ({1}). ", alvo, porque) + (T("O valor calculado está dentro de 25 % do nominal.") if perto else fora) + (T(" Avaliação para USB Full Speed (12 Mb/s).") if tp == "usb" else ""),
                            conserto="" if perto or curto else T("Ajustar a largura e o espaçamento do par, com plano de GND contínuo sob as trilhas."), pecas=[], redes=[a, b], linha=[], volta=[], **_meio(ctx, a)))
    for r in [r for r in redes if r in med and r not in em_par and classe[r] != "lento"][:30]:
        z, ef, sem = med[r]
        comp = ctx.geo.comprimento(r)
        crit = 25.0 if classe[r] == "rapido" else 1e9      # subida de 1 ns: 1/6 do comprimento dela na placa
        cartoes.append(dict(id=r, titulo=T("Rede {0}", r), valor=T("{0} Ω em média · {1} mm", num(z, 0), num(comp, 0)) + (T(" · {0} mm sem GND adjacente", num(sem, 0)) if sem > 1 else ""), veredito=ATENCAO if sem > 5 and comp > crit else OK,
                            texto=(T("Sinal do oscilador: a impedância característica não é critério de projeto; o requisito é o comprimento reduzido.") if classe[r] == "cristal" else
                                   T("Sinal sem borda rápida identificada pelo nome da rede: a impedância é informativa, e o caminho de retorno é avaliado na verificação própria.") if classe[r] == "comum" else
                                   maiuscula(tipos[r]) + ". " + (T("Comprimento inferior ao crítico ({0} mm): não requer controle de impedância.", num(crit, 0)) if comp <= crit else
                                                                   T("Comprimento superior ao crítico para sinal de borda rápida: recomenda-se resistor série de 22 a 33 Ω junto ao transmissor."))),
                            conserto=T("Completar o plano de GND sob a trilha ou ao lado dela no trecho sem referência.") if sem > 5 and comp > crit else "", pecas=[], redes=[r], linha=[], volta=[], **_meio(ctx, r)))
    vs = [t[6] for t in trechos if t[6] is not None]
    a, b = (max(20, math.floor(min(vs) / 10) * 10), math.ceil(max(vs) / 10) * 10) if vs else (40, 150)
    for t in trechos:
        t[6] = None if t[6] is None else round((t[6] - a) / max(b - a, 1), 3)
    return dict(resumo=T("Impedância das trilhas de sinal entre {0} e {1} Ω.", num(min(vs), 0), num(max(vs), 0)) if vs else T("Nenhuma trilha de sinal possui referência de GND para o cálculo da impedância."), imagens=None, caixa=None, trechos=trechos, cartoes=cartoes,
                legenda=dict(min=T("{0} Ω", num(a, 0)), max=T("{0} Ω", num(b, 0)), titulo=T("Impedância da trilha"), cinza=T("Sem GND adjacente")), faltam=[],
                nota=T("Método: equações fechadas de microstrip, guia coplanar com plano e stripline, com o εr do empilhamento (4,5 quando não declarado). Tolerância típica do método: 10 a 15 %.")
                     + ("" if orcamento > 0 else T(" Foram calculados os sinais rápidos e os de maior comprimento.")))


def _meio(ctx, rede):
    t = max(ctx.placa.trilhas_de(rede), key=lambda t: math.hypot(t.x2 - t.x1, t.y2 - t.y1))
    return dict(x=(t.x1 + t.x2) / 2, y=(t.y1 + t.y2) / 2, lado="base" if _face(ctx, t.camada) == "base" else "topo")


# ------------------------------------------------------------------ loop e retorno

def _caminho_principal(ctx, rede):
    """O trajeto mais comprido entre duas peças da rede, pelo cobre."""
    melhor = None
    refs = [r for r, _ in ctx.cat.na_rede.get(rede, []) if ctx.cat.tipo[r] not in ("teste", "mecanica", "capacitor")]
    refs = list(dict.fromkeys(refs))[:6]
    for i, a in enumerate(refs):
        for b in refs[i + 1:]:
            r = ctx.geo.rota(rede, [d for d in ctx.placa.pads_de(a) if d.rede == rede], [d for d in ctx.placa.pads_de(b) if d.rede == rede])
            if r and len(r.pontos) > 1 and (melhor is None or r.comprimento > melhor[0].comprimento):
                melhor = r, a, b
    return melhor


def _volta(ctx, pts, h):
    # se a volta não fecha por perto, procura mais longe: o corte no GND pode ser comprido
    return _volta_em(ctx, pts, h, 8.0) or _volta_em(ctx, pts, h, 30.0)


def _volta_em(ctx, pts, h, m):
    """Por onde a corrente volta: anda no GND (qualquer camada) grudada na trilha, contornando o que corta a malha."""
    ln = LineString([(x, y) for x, y, _ in pts])
    if ln.length < 0.3:
        return None
    volta = nucleo.volta([ctx.geo.chao(c.nome) for c in ctx.placa.cobres], ln.coords, h, m)
    return (volta, ln) if volta else None


def l_por_metro(w, s, embaixo):
    """Indutância por metro do par ida e volta, com a volta a s da ida."""
    if embaixo:
        return MU0 / 2 / math.pi * math.log(8 * s / w + w / 4 / s)
    return MU0 / math.pi * math.log(max(4 * (s + w) / w, 1.3))


def _voltas(anel, p):
    """Quantas vezes a curva dá a volta no ponto."""
    a = 0.0
    for (x0, y0), (x1, y1) in zip(anel, anel[1:]):
        d = math.atan2(y1 - p.y, x1 - p.x) - math.atan2(y0 - p.y, x0 - p.x)
        a += (d + math.pi) % (2 * math.pi) - math.pi
    return round(a / 2 / math.pi)


def _laco(ctx, viz, pts, w):
    """(área mm², indutância nH, comprimento mm, volta, maior afastamento mm) de um trajeto."""
    cams = [c for _, _, c in pts if c != "pad"]
    cam = max(set(cams), key=cams.count) if cams else viz.cobres[0]
    vz = ctx.geo.vizinhas(cam)
    h = viz.distancia(cam, vz[0])[0] if vz else 1.5
    r = _volta(ctx, pts, h)
    if not r:
        return None
    volta, ln = r
    n = max(2, math.ceil(ln.length / 0.5))
    area = ind = 0.0
    for i in range(n):
        p = ln.interpolate((i + .5) / n, normalized=True)
        folga, planos = viz.ver(cam, p.x, p.y, w)
        if planos:
            s = min(a for a, _ in planos)
            if folga is not None and folga < s:
                s = (s + folga) / 2                       # a volta se divide entre o plano e o GND do lado
        else:
            s = min(folga if folga is not None else 0.4, 0.4)
        area += s * ln.length / n
        ind += l_por_metro(w, s, bool(planos)) * ln.length / n * 1e-3
    # onde a volta se afasta da trilha, soma a área de verdade entre as duas
    vl = LineString(volta) if len(volta) > 1 else Point(volta[0])
    maior = max(*(ln.distance(Point(q)) for q in volta), *(vl.distance(ln.interpolate(k / 40, normalized=True)) for k in range(41)))
    anel = [*ln.coords, *volta, ln.coords[0]]
    # trilha que dá a volta em si mesma também fecha áreas; só conta o que ficou mesmo entre a ida e a volta
    faces = [q for q in polygonize(unary_union([LineString(anel)])) if _voltas(anel, q.representative_point())]
    if maior > 0.6:
        abre = unary_union(faces).difference(ln.buffer(0.4))
        longe = [q for q in volta if ln.distance(Point(q)) > 0.6]
        comp = sum(math.dist(q, k) for q, k in zip(longe, longe[1:]) if math.dist(q, k) < 1) / 2
        if abre.area > 0.3 and comp > 0:
            area += abre.area
            ind += l_por_metro(w, abre.area / comp, False) * comp * 1e-3
    return area, ind * 1e9, ln.length, volta, max(maior, min([a for a, _ in viz.ver(cam, *ln.interpolate(.5, normalized=True).coords[0], w)[1]] or [0])), cam, faces


def campo(area_mm2, f=100e6, i=1e-3, r=3.0):
    """Campo irradiado por um laço pequeno, com o reflexo do chão (µV/m)."""
    return 2.63e-14 * f * f * area_mm2 * 1e-6 * i / r * 1e6


def loop(ctx):
    viz, cartoes, trechos = _Vizinhanca(ctx), [], []
    peso = {"rapido": 0, "cristal": 0, "comum": 1}
    redes = [(peso[c], -ctx.geo.comprimento(r), r, c) for r in _sinais(ctx) if (c := classe_do_sinal(ctx, r)) in peso]
    nome_cl = {"rapido": "", "cristal": "", "comum": ""}
    feitos, pesada = [], len(ctx.placa.trilhas) > 5000
    for _, _, r, cl in sorted(redes)[:25 if pesada else 45]:
        m = _caminho_principal(ctx, r)
        if not m:
            continue
        rota, a, b = m
        w = sorted(t.largura for t in ctx.placa.trilhas_de(r))[len(ctx.placa.trilhas_de(r)) // 2]
        feitos.append((r, T("Rede {0}", r), nome_cl[cl], cl, rota.pontos, w, [a, b], _laco(ctx, viz, rota.pontos, w)))
    # laço de cada CI com o capacitor dele: é o que mais irradia em placa com micro
    from .checagens import desacoplamento
    for it in desacoplamento(ctx):
        if len(it.linha) > 1 and len(feitos) < (45 if pesada else 90):
            t = ctx.placa.trilhas_de(it.redes[0])
            w = sorted(x.largura for x in t)[len(t) // 2] if t else 0.3
            feitos.append((it.titulo, T("{0} até o {1}", it.titulo, it.pecas[-1]), "", "cap", it.linha, w, it.pecas, _laco(ctx, viz, it.linha, w)))
    for r, titulo, tipo, cl, pts, w, refs, l in feitos:
        redes_c = [r] if cl != "cap" else [next((n for n in ctx.cat.alimentacao if f"({n})" in pt(r)), "")]
        meio = pts[len(pts) // 2]
        base = dict(id=("cap:" if cl == "cap" else "") + r, titulo=titulo, pecas=refs, redes=[n for n in redes_c if n], linha=[list(p) for p in pts], x=meio[0], y=meio[1])
        if not l:
            cartoes.append(dict(base, valor=T("Sem caminho de retorno contínuo pelo GND"), veredito=NAO_AVALIADO, texto=T("Não há GND contínuo entre as extremidades da trilha para fechar o laço de corrente."), conserto=T("Completar o plano de GND entre as extremidades da trilha."), volta=[], area=0, lado="topo", ind=0, comp=0, campo=0))
            continue
        area, ind, comp, volta, maior, cam, faces = l
        lim = {"rapido": 60.0, "cristal": 40.0, "cap": 15.0}.get(cl, 150.0)
        ruim = area > lim
        lam = C0 / math.sqrt(3.2) / 20 / (comp * 1e-3) / 1e6
        e = campo(area)
        texto = (T("O laço formado pela trilha (laranja) e pelo retorno no GND (azul) tem {0} mm² e {1} nH. ", num(area), num(ind))
                 + (T("A indutância do laço limita a resposta do capacitor aos transitórios do CI. ") if cl == "cap" else T("Afastamento máximo entre sinal e retorno: {0} mm. ", num(maior)))
                 + T("Campo calculado para 1 mA a 100 MHz: {0} µV/m a 3 m (limite da CISPR 32, classe B: 100 µV/m). ", num(e, 1 if e >= 1 else 2))
                 + T("A trilha atinge λ/20 em {0}.", T("{0} MHz", num(lam, 0)) if lam < 1000 else T("{0} GHz", num(lam / 1000))))
        cartoes.append(dict(base, valor=T("{0} mm² · {1} nH · {2} mm", num(area), num(ind), num(comp, 0)), veredito=ATENCAO if ruim else OK, texto=texto, tipo=tipo,
                            conserto=("" if not ruim else T("Aproximar o capacitor do pino e ligar o terminal de GND ao plano por via próxima.") if cl == "cap" else T("Reduzir o comprimento da trilha e manter o plano de GND contínuo sob ela.")),
                            volta=[list(p) for p in volta], cheio=[[[round(v, 3) for q in f.exterior.coords[:-1] for v in q]] for f in faces if f.area > 0.01], area=area, ind=ind, comp=comp, campo=e, lado="base" if _face(ctx, cam) == "base" else "topo"))
    cartoes.sort(key=lambda c: (c["veredito"] != ATENCAO, -c["area"]))
    # no mapa geral, a cor diz a distância entre a trilha e a volta dela
    n = 0
    for _, _, r, _ in sorted(redes):
        for t in ctx.placa.trilhas_de(r):
            c = math.hypot(t.x2 - t.x1, t.y2 - t.y1)
            k = max(1, min(40, round(c / 1.5)))
            for i in range(k) if c > 0.02 and n < 6000 else ():
                n += 1
                f0, f1, fm = i / k, (i + 1) / k, (i + .5) / k
                folga, planos = viz.ver(t.camada, t.x1 + (t.x2 - t.x1) * fm, t.y1 + (t.y2 - t.y1) * fm, t.largura)
                s = min([a for a, _ in planos] + ([folga] if folga is not None else []) or [9])
                trechos.append([*(round(q, 3) for q in (t.x1 + (t.x2 - t.x1) * f0, t.y1 + (t.y2 - t.y1) * f0, t.x1 + (t.x2 - t.x1) * f1, t.y1 + (t.y2 - t.y1) * f1, t.largura)), _face(ctx, t.camada), round(min(s / 2.0, 1), 3), r])
    com = [c for c in cartoes if c["area"]]
    pior = max(com, key=lambda c: c["area"]) if com else None
    return dict(resumo=T("Maior laço: {0}, com {1} mm² e {2} nH.", pior['titulo'], num(pior['area']), num(pior['ind'])) if pior else T("Não há laço de sinal para cálculo."), imagens=None, caixa=None, trechos=trechos, cartoes=cartoes, faltam=[],
                legenda=dict(min="0 mm", max=T("2 mm ou mais"), titulo=T("Distância até o GND de retorno")),
                nota=T("Método: em alta frequência, a corrente de retorno segue o caminho de menor indutância, pelo GND mais próximo da trilha. A conformidade de EMC é determinada por ensaio em laboratório."))


FAZER = {"calor": calor, "loop": loop, "impedancia": impedancia, "queda": queda}


def fazer(nome, placa, geo, dados):
    r = FAZER[nome](Contexto(placa, geo, dados))
    for c in r["cartoes"]:
        c.update({k: maiuscula(c.get(k)) for k in ("titulo", "valor", "texto", "conserto")}, justificativa="")
        c["chave"] = f"mapa:{nome}|{pt(c['titulo'])}|{pt(c['valor'])}"
    return dict(r, nome=nome, titulo=T(NOMES[nome]))


__all__ = ["fazer", "NOMES", "ATIVOS"]
