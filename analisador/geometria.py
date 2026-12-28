"""Contas de geometria: cobre por rede, caminho entre pads e trechos sem GND do outro lado."""
from __future__ import annotations

import heapq
import math
import os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import cached_property

import numpy as np
import shapely
from shapely import clip_by_rect, make_valid
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import linemerge, unary_union
from shapely.strtree import STRtree

from .nucleo import Chao
from .pecas import eh_gnd

_N = os.cpu_count() or 1
JUNTOS = min(8, _N - 1 if _N > 2 else _N)          # sobra um núcleo para a janela e o 3D


def poligonos(g):
    """Só a parte de área da geometria, como lista de Polygon."""
    if g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    if hasattr(g, "geoms"):
        return [p for x in g.geoms for p in poligonos(x)]
    return []


def linhas(g):
    if g.is_empty:
        return []
    if g.geom_type == "LineString":
        return [g]
    if hasattr(g, "geoms"):
        return [p for x in g.geoms for p in linhas(x)]
    return []


def _area(pontos, recortes=()):
    if len(pontos) < 3:
        return Polygon()
    # As malhas do KiCad vêm com os furos costurados por uma fenda; o buffer(0) refaz os furos.
    p = Polygon(pontos, [r for r in recortes if len(r) >= 3])
    if not p.is_valid:
        q = p.buffer(0)
        p = q if q.area > 0.98 * p.area else make_valid(p)
    return MultiPolygon(poligonos(p)) if not p.is_empty else Polygon()


def _areas(contornos):
    """O mesmo que `_area` para muitos contornos simples de uma vez. Só o que sai inválido passa pelo conserto."""
    saida = [Polygon()] * len(contornos)
    bons = [i for i, c in enumerate(contornos) if len(c) >= 3]
    if bons:
        n = [len(contornos[i]) for i in bons]
        ps = shapely.polygons(shapely.linearrings(np.array([q for i in bons for q in contornos[i]], float), indices=np.repeat(np.arange(len(bons)), n)))
        for i, p, ok in zip(bons, ps, shapely.is_valid(ps)):
            saida[i] = p if ok else _area(contornos[i])
    return saida


@dataclass
class Rota:
    comprimento: float
    menor_largura: float | None
    ponto_estreito: tuple | None
    pontos: list          # [(x, y, camada)]


class Geo:
    def __init__(self, placa):
        self.placa = placa
        self._grafos = {}
        self._sem_gnd = {}
        self._chao = {}
        self._nativo = {}
        self._plano = {}

    @cached_property
    def cobre(self):
        """{(camada, rede): MultiPolygon}"""
        partes = defaultdict(list)
        p = self.placa
        if p.trilhas:
            xy = np.array([((t.x1, t.y1), (t.x2, t.y2)) for t in p.trilhas], float)
            for t, a in zip(p.trilhas, shapely.buffer(shapely.linestrings(xy), np.array([max(t.largura, 0.02) / 2 for t in p.trilhas]), quad_segs=5)):
                partes[t.camada, t.rede].append(a)
        for d, a in zip(p.pads, _areas([d.contorno for d in p.pads])):
            partes[d.camada, d.rede].append(a)
        malhas = defaultdict(list)
        for m in p.malhas:
            malhas[m.camada, m.rede].append(m)
            partes[m.camada, m.rede]
        # a união roda fora do Python, então vale usar todos os núcleos; as redes maiores vão primeiro
        def juntar(k):
            return MultiPolygon(poligonos(unary_union(partes[k] + [_area(m.pontos, m.recortes) for m in malhas[k]])))
        ordem = sorted(partes, key=lambda k: -len(partes[k]) - sum(len(m.pontos) for m in malhas[k]))
        with ThreadPoolExecutor(JUNTOS) as ex:
            feito = dict(zip(ordem, ex.map(juntar, ordem)))
        return {k: feito[k] for k in partes}

    @staticmethod
    def _linha(t):
        if (t.x1, t.y1) == (t.x2, t.y2):
            return Point(t.x1, t.y1)
        return LineString([(t.x1, t.y1), (t.x2, t.y2)])

    @cached_property
    def gnd(self):
        """{camada: área de GND}"""
        def juntar(nome):
            g = [v for (cam, rede), v in self.cobre.items() if cam == nome and eh_gnd(rede)]
            return unary_union(g) if len(g) > 1 else g[0] if g else Polygon()
        self.cobre      # noqa: B018 - pronto antes de dividir o trabalho
        nomes = [c.nome for c in self.placa.cobres]
        with ThreadPoolExecutor(JUNTOS) as ex:
            return dict(zip(nomes, ex.map(juntar, nomes)))

    def chao(self, camada):
        """O GND da camada para consultas de distância e retorno, sem as ilhas pequenas."""
        if camada not in self._nativo:
            self._nativo[camada] = Chao([q for q in poligonos(self.gnd.get(camada, Polygon())) if q.area >= 20])
        return self._nativo[camada]

    def tem_plano(self, camada):
        if camada not in self._plano:
            area = Polygon(self.placa.contorno).area if len(self.placa.contorno) >= 3 else 0
            self._plano[camada] = area > 0 and self.gnd.get(camada, Polygon()).area > 0.25 * area
        return self._plano[camada]

    def vizinhas(self, camada):
        nomes = [c.nome for c in self.placa.cobres]
        if camada not in nomes:
            return []
        i = nomes.index(camada)
        return [nomes[j] for j in (i - 1, i + 1) if 0 <= j < len(nomes)]

    # ---------- medidas da rede ----------
    def comprimento(self, rede):
        return sum(math.hypot(t.x2 - t.x1, t.y2 - t.y1) for t in self.placa.trilhas_de(rede))

    def larguras(self, rede):
        return sorted({round(t.largura, 3) for t in self.placa.trilhas_de(rede)})

    def sem_gnd(self, rede):
        if rede not in self._sem_gnd:
            self._sem_gnd[rede] = self._calcular_sem_gnd(rede)
        return self._sem_gnd[rede]

    def preparar_sem_gnd(self, redes):
        """Calcula várias redes ao mesmo tempo; as consultas seguintes só leem o resultado."""
        redes = [r for r in dict.fromkeys(redes) if r not in self._sem_gnd]
        if len(redes) < 2 or JUNTOS < 2:
            return
        self._xy_multi      # noqa: B018 - e os valores guardados na primeira leitura
        for c in self.placa.cobres:
            self.tem_plano(c.nome)
            self._recorte(c.nome, (0, 0, 0, 0), 0)      # monta os índices antes, uma vez só
        with ThreadPoolExecutor(JUNTOS) as ex:
            self._sem_gnd.update(zip(redes, ex.map(self._calcular_sem_gnd, redes)))

    def _calcular_sem_gnd(self, rede):
        """Trechos da rede sem GND por perto: nem na camada vizinha, nem ao lado, na mesma camada.

        O GND ao lado conta quando está a até 1 mm da borda da trilha (e nunca mais longe que o GND da outra camada),
        porque a corrente volta pelo GND mais próximo. Ilhas pequenas de cobre não contam.
        Devolve (total_mm, maior_trecho_mm, [pontos do maior trecho], camada) ou None se não há GND de referência.
        Fica de fora 1 mm em volta das vias e pinos passantes da própria rede: ali o furo no GND é obrigatório.
        """
        por_camada = defaultdict(list)
        for t in self.placa.trilhas_de(rede):
            if (t.x1, t.y1) != (t.x2, t.y2):
                por_camada[t.camada].append(self._linha(t))
        if not por_camada:
            return None
        proprios = [Point(p.x, p.y).buffer(1.0) for p in self.placa.pads_da(rede)
                    if self._passante(p)]
        folga = unary_union(proprios) if proprios else Polygon()
        total, maior, pontos, cam = 0.0, 0.0, [], ""
        avaliou = False
        for camada, ls in por_camada.items():
            refs = [v for v in self.vizinhas(camada) if self.tem_plano(v)]
            if not refs and not self.tem_plano(camada):
                continue
            avaliou = True
            larg = max(t.largura for t in self.placa.trilhas_de(rede) if t.camada == camada)
            resto = unary_union(ls)
            if not folga.is_empty:
                resto = resto.difference(folga)
            for v in refs:
                if resto.is_empty:
                    break
                resto = resto.difference(self._recorte(v, resto.bounds, 0.1))
            if not resto.is_empty and self.tem_plano(camada):
                d = self._alcance_lateral(camada) + larg / 2
                perto = [q for q in poligonos(self._recorte(camada, resto.bounds, d + 0.1)) if q.area >= 1]
                if perto:
                    resto = resto.difference(unary_union([q.simplify(0.01).buffer(d, quad_segs=4) for q in perto]))
            junto = linhas(resto)
            if len(junto) > 1:
                junto = linhas(linemerge(junto))
            for l in junto:
                total += l.length
                if l.length > maior:
                    maior, pontos, cam = l.length, list(l.coords), camada
        return (total, maior, pontos, cam) if avaliou else None

    def _recorte(self, camada, b, folga):
        """Só o GND em volta do trecho: comparar com a malha inteira a cada rede seria muito lento."""
        if camada not in self._chao:
            # ilhas pequenas de cobre não contam como caminho de volta
            ps = [q for q in poligonos(self.gnd[camada]) if q.area >= 20]
            self._chao[camada] = ps, STRtree(ps)
        ps, arv = self._chao[camada]
        x0, y0, x1, y1 = b[0] - folga, b[1] - folga, b[2] + folga, b[3] + folga
        saida = []
        if x1 <= x0 or y1 <= y0:
            return MultiPolygon()
        for i in arv.query(box(x0, y0, x1, y1)):
            c = clip_by_rect(ps[i], x0, y0, x1, y1)
            saida += poligonos(c if c.is_valid else c.buffer(0))
        return MultiPolygon(saida) if len(saida) < 2 else unary_union(saida)

    def _alcance_lateral(self, camada):
        nomes = [c.nome for c in self.placa.camadas]
        i = nomes.index(camada) if camada in nomes else 0
        iso = [c.espessura for c in self.placa.camadas[max(0, i - 1):i + 2] if c.tipo == "isolante" and c.espessura]
        return min([1.0, *iso])

    @cached_property
    def _xy_multi(self):
        """Pontos com pad em mais de uma camada: vias e pinos passantes."""
        cam = defaultdict(set)
        for p in self.placa.pads:
            cam[round(p.x, 2), round(p.y, 2)].add(p.camada)
        return {k for k, v in cam.items() if len(v) > 1}

    def _passante(self, p):
        return (round(p.x, 2), round(p.y, 2)) in self._xy_multi

    # ---------- caminho entre pads ----------
    def _grafo(self, rede):
        if rede in self._grafos:
            return self._grafos[rede]
        viz = defaultdict(list)

        def liga(a, b, d, larg):
            viz[a].append((b, d, larg))
            viz[b].append((a, d, larg))

        pads = self.placa.pads_da(rede)
        for camada in {p.camada for p in pads} | {t.camada for t in self.placa.trilhas_de(rede)}:
            ts = [t for t in self.placa.trilhas_de(rede) if t.camada == camada]
            geos = [self._linha(t) for t in ts]
            nos = {(round(x, 3), round(y, 3)) for t in ts for x, y in ((t.x1, t.y1), (t.x2, t.y2))}
            arv = STRtree(geos) if geos else None
            cortes = defaultdict(list)
            for x, y in nos:
                pt = Point(x, y)
                for i in arv.query(pt.buffer(max(t.largura for t in ts) / 2 + 0.01)):
                    # emenda: a ponta de uma trilha encostada no meio de outra
                    if geos[i].distance(pt) <= ts[i].largura / 2 + 0.005:
                        cortes[i].append((x, y))
            for i, t in enumerate(ts):
                if geos[i].geom_type == "Point":
                    continue
                pos = sorted((geos[i].project(Point(c)), c) for c in cortes[i])
                for (d0, a), (d1, b) in zip(pos, pos[1:]):
                    if a != b:
                        liga((camada, *a), (camada, *b), max(d1 - d0, 0.0), t.largura)
            for p in pads:
                if p.camada != camada:
                    continue
                no = ("pad", round(p.x, 2), round(p.y, 2))
                viz[no]
                forma = _area(p.contorno).buffer(0.02)
                if arv is None or forma.is_empty:
                    continue
                for i in arv.query(forma):
                    if not geos[i].intersects(forma):
                        continue
                    for c in cortes[i]:
                        if forma.intersects(Point(c)):
                            liga(no, (camada, *c), math.hypot(c[0] - p.x, c[1] - p.y), None)
                    if not any(forma.intersects(Point(c)) for c in cortes[i]):
                        # a trilha atravessa o pad sem parar nele
                        for c in cortes[i]:
                            liga(no, (camada, *c), math.hypot(c[0] - p.x, c[1] - p.y), ts[i].largura)
            for m in self.placa.malhas_da(rede):
                if m.camada != camada:
                    continue
                for area in poligonos(_area(m.pontos, m.recortes)):
                    perto = area.buffer(0.02)
                    dentro = [("pad", round(p.x, 2), round(p.y, 2)) for p in pads
                              if p.camada == camada and perto.intersects(_area(p.contorno))]
                    dentro += [(camada, *c) for c in nos if perto.intersects(Point(c))]
                    if len(dentro) > 400:
                        continue
                    for i, a in enumerate(dentro):
                        for b in dentro[i + 1:]:
                            liga(a, b, math.hypot(a[1] - b[1], a[2] - b[2]), None)
        self._grafos[rede] = viz
        return viz

    def rota(self, rede, origens, destinos):
        """Menor caminho de cobre entre dois grupos de pads. None se não houver."""
        viz = self._grafo(rede)
        ini = {("pad", round(p.x, 2), round(p.y, 2)) for p in origens}
        fim = {("pad", round(p.x, 2), round(p.y, 2)) for p in destinos}
        if ini & fim:
            return Rota(0.0, None, None, [])
        dist = {n: 0.0 for n in ini}
        ant = {}
        fila = [(0.0, n) for n in ini]
        heapq.heapify(fila)
        while fila:
            d, n = heapq.heappop(fila)
            if d > dist.get(n, math.inf):
                continue
            if n in fim:
                pts, menor, onde = [n], None, None
                while n in ant:
                    a, larg = ant[n]
                    if larg and (menor is None or larg < menor):
                        menor, onde = larg, ((a[1] + n[1]) / 2, (a[2] + n[2]) / 2)
                    pts.append(a)
                    n = a
                pts.reverse()
                return Rota(d, menor, onde, [(p[1], p[2], p[0]) for p in pts])
            for b, dd, larg in viz.get(n, ()):
                nd = d + dd
                if nd < dist.get(b, math.inf) - 1e-9:
                    dist[b] = nd
                    ant[b] = (n, larg)
                    heapq.heappush(fila, (nd, b))
        return None
