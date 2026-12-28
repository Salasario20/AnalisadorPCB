"""Relatório em PDF. O destino nunca pode ser um arquivo da placa."""
from __future__ import annotations

import datetime
import hashlib
import io
import os
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Flowable, Frame, Image, KeepTogether, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle)

from reportlab.pdfgen.canvas import Canvas

from .idioma import HTML, T as tr, atual, data, fonte
from .checagens import ACEITO, CORRIGIR, ENSAIO, GRUPOS, NAO_SE_APLICA, OK, RECOMENDACAO, Contexto, maiuscula, num, origem
from .geometria import poligonos
from .pecas import eh_gnd

COR = {CORRIGIR: "#b3261e", ENSAIO: "#2b5c9e", ACEITO: "#1c6b41", RECOMENDACAO: "#8a5a00", OK: "#1c6b41", NAO_SE_APLICA: "#59646b"}
TINTA, CINZA, LINHA = colors.HexColor("#15191c"), colors.HexColor("#4d585f"), colors.HexColor("#d5dbde")
LARG = A4[0] - 36 * mm


class ErroDePdf(Exception):
    pass


def conferir_destino(sessao, destino):
    """Completa o .pdf e recusa escrever em cima de qualquer coisa que não seja PDF."""
    if not destino.lower().endswith(".pdf"):
        destino += ".pdf"
    if os.path.exists(destino):
        if os.path.samefile(destino, sessao.placa.caminho):
            raise ErroDePdf(tr("O nome escolhido é o do arquivo da placa. Escolha outro nome para o PDF."))
        with open(destino, "rb") as f:
            inicio = f.read(5)
        if inicio and inicio != b"%PDF-":
            raise ErroDePdf(tr("Já existe um arquivo com esse nome que não é um PDF. Escolha outro nome."))
    return destino


def _fontes():
    pasta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "fontes")
    if "Inter" not in pdfmetrics.getRegisteredFontNames():
        for nome, arq in (("Inter", "Inter-500.ttf"), ("Inter-6", "Inter-600.ttf"), ("Inter-8", "Inter-800.ttf")):
            pdfmetrics.registerFont(TTFont(nome, os.path.join(pasta, arq)))
        pdfmetrics.registerFontFamily("Inter", normal="Inter", bold="Inter-8", italic="Inter", boldItalic="Inter-8")


def _e(nome, fonte="Inter", tam=9.5, ent=None, cor=TINTA, **k):
    return ParagraphStyle(nome, fontName=fonte, fontSize=tam, leading=ent or tam * 1.45, textColor=cor, **k)


def _t(s):
    return escape(str(s))


class Mapa(Flowable):
    """A placa vista de cima, em vetor, com a numeração dos pontos."""

    def __init__(self, sessao, itens, nums, lado, largura):
        super().__init__()
        self.nums = nums
        self.s, self.itens, self.lado = sessao, itens, lado
        c = sessao.placa.contorno
        self.x0, self.y0 = min(x for x, _ in c), min(y for _, y in c)
        self.w, self.h = max(x for x, _ in c) - self.x0, max(y for _, y in c) - self.y0
        self.k = min(largura / self.w, 125 * mm / self.h)
        self.width, self.height = largura, self.h * self.k

    def wrap(self, *_):
        return self.width, self.height

    def _xy(self, x, y):
        x = x - self.x0
        if self.lado == "base":
            x = self.w - x
        return x * self.k, (y - self.y0) * self.k

    def _poli(self, p):
        c = self.canv.beginPath()
        for anel in (p.exterior, *p.interiors):
            for i, (x, y) in enumerate(anel.coords):
                a = self._xy(x, y)
                c.moveTo(*a) if i == 0 else c.lineTo(*a)
            c.close()
        return c

    def draw(self):
        cv, pl = self.canv, self.s.placa
        cv.translate((self.width - self.w * self.k) / 2, 0)
        cam = (pl.cobres[0] if self.lado == "topo" else pl.cobres[-1]).nome
        p = cv.beginPath()
        for i, (x, y) in enumerate(pl.contorno):
            a = self._xy(x, y)
            p.moveTo(*a) if i == 0 else p.lineTo(*a)
        p.close()
        cv.setFillColor(colors.HexColor("#f3f6f7"))
        cv.setStrokeColor(colors.HexColor("#7d8a92"))
        cv.setLineWidth(1)
        cv.drawPath(p, 1, 1)
        for (c, rede), area in self.s.geo.cobre.items():
            if c != cam:
                continue
            cv.setFillColor(colors.HexColor("#dfe7ea" if eh_gnd(rede) else "#9db4c0"))
            for q in poligonos(area.simplify(0.02)):
                cv.drawPath(self._poli(q), 0, 1, fillMode=0)
        cv.setStrokeColor(colors.HexColor("#3d4a52"))
        cv.setLineWidth(0.5)
        for pc in pl.pecas.values():
            pads = pl.pads_de(pc.ref)
            if pc.lado != self.lado or not pads or not pc.pinos:
                continue
            xs, ys = [x for q in pads for x, _ in q.contorno], [y for q in pads for _, y in q.contorno]
            a, b = self._xy(min(xs), min(ys)), self._xy(max(xs), max(ys))
            x, y, w, h = min(a[0], b[0]), a[1], abs(b[0] - a[0]), b[1] - a[1]
            cv.roundRect(x, y, w, h, 1.5, 1, 0)
            t = min(7, max(4.5, w / max(len(pc.ref), 2) * 1.3))
            cv.setFont("Inter-8", t)
            cv.setFillColor(colors.HexColor("#2a353b"))
            cv.drawCentredString(x + w / 2, y + h / 2 - t * 0.35, pc.ref)
        postos = []
        r = 6.6
        for i in self.itens:
            x, y = self._xy(i.x, i.y)
            ox, oy = x, y
            n = 0
            # empurra o número para o lado quando já há outro no lugar
            while any((x - a) ** 2 + (y - b) ** 2 < (2.1 * r) ** 2 for a, b in postos) and n < 40:
                n += 1
                x, y = ox + (n % 8 - 3.5) * r * 0.9, oy + (n // 8 + 1) * r * 2.1
            postos.append((x, y))
            cv.setStrokeColor(colors.HexColor(COR[i.veredito]))
            cv.setLineWidth(0.9)
            if n:
                cv.line(ox, oy, x, y)
            cv.setFillColor(colors.HexColor(COR[i.veredito]))
            cv.setStrokeColor(colors.white)
            cv.circle(x, y, r, 1, 1)
            cv.setFillColor(colors.white)
            cv.setFont("Inter-8", 7.2)
            cv.drawCentredString(x, y - 2.6, str(self.nums[i.id]))


def _tabela(linhas, larguras, extra=()):
    return Table(linhas, colWidths=larguras, repeatRows=1, style=TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, 0), 1.2, TINTA), ("LINEBELOW", (0, 1), (-1, -1), 0.5, LINHA),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 6), *extra]))


def _foto(dados, larg):
    w, h = ImageReader(io.BytesIO(dados)).getSize()
    return Image(io.BytesIO(dados), larg, larg * h / w)


def _barra(leg):
    from .mapas import cor
    n = 60
    cs = cor([i / (n - 1) for i in range(n)])
    d = Table([[""] * n], colWidths=[52 * mm / n] * n, rowHeights=[3.2 * mm], style=TableStyle([("BACKGROUND", (i, 0), (i, 0), colors.Color(*(c / 255 for c in cs[i]))) for i in range(n)]))
    return d


class _Paginas(Canvas):
    """Guarda as páginas para poder escrever "Página x de y" no fim."""

    def __init__(self, *a, rodape=None, **k):
        super().__init__(*a, **k)
        self._prontas, self._rodape = [], rodape

    def showPage(self):
        self._prontas.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        n = len(self._prontas)
        for q in self._prontas:
            self.__dict__.update(q)
            self._rodape(self, self._pageNumber, n)
            super().showPage()
        super().save()


MAPAS = {
    "calor": ("Análise térmica", "Distribuição de temperatura na placa com consumo máximo simultâneo de todos os componentes, por condução no cobre e no FR-4 e convecção natural nas duas faces.",
              ("Componente", "Resultado", "Situação")),
    "loop": ("Laços de corrente e emissão radiada", "Área e indutância do laço formado por cada sinal e pelo retorno correspondente no GND. A área do laço determina a emissão radiada em modo diferencial e a suscetibilidade a ruído.",
             ("Laço", "Área", "Indutância", "Comprimento", "Campo a 3 m", "Situação")),
    "impedancia": ("Impedância das trilhas", "Impedância característica das trilhas de sinal, comparada ao comprimento crítico de cada classe de sinal.", ("Sinal", "Resultado", "Situação")),
    "queda": ("Queda de tensão na alimentação", "Queda resistiva no cobre entre a origem de cada rede de alimentação e as cargas, com consumo máximo.", ("Rede", "Queda máxima", "Situação")),
}
METODOS = (
    ("Desacoplamento e retorno", "Distâncias medidas sobre o cobre real, extraído do arquivo da placa, com critérios de boa prática de projeto."),
    ("Capacidade de corrente", "IPC-2221, com elevação de 10 °C, avaliada no trecho mais estreito entre a origem e a carga."),
    ("Regulador linear", "Potência dissipada multiplicada por θJA do encapsulamento, na condição de placa JEDEC do datasheet."),
    ("Térmica", "Diferenças finitas em regime permanente, com a área exata de cobre de cada camada."),
    ("Laços de corrente", "Caminho de menor indutância no GND. Campo calculado para laço elétrico pequeno, com 1 mA a 100 MHz."),
    ("Impedância", "Equações fechadas de microstrip, guia coplanar com plano e stripline."),
    ("Queda de tensão", "Malha resistiva do cobre por camada, com vias."),
    ("Revisão do circuito", "Análise da netlist assistida por inteligência artificial (Claude, Anthropic), com conclusão individual de cada ponto."),
)
REFERENCIAS = ("IPC-2221, Generic Standard on Printed Board Design", "CISPR 32, Electromagnetic compatibility of multimedia equipment", "ISO 11898-2, Road vehicles: Controller area network, high-speed medium access unit",
               "ST AN2867, Oscillator design guide for STM8AF/AL/S and STM32 microcontrollers", "Datasheets dos componentes, citados na tabela de parâmetros")


def gerar(sessao, destino, imagens=None):
    destino = conferir_destino(sessao, destino)
    c = sessao.claude()
    if not c["pronta"] or c["avaliando"]:
        raise ErroDePdf(tr("O relatório só é emitido com todos os pontos concluídos."))
    _fontes()
    imagens = imagens or {}
    s, pl, itens, r = sessao, sessao.placa, sessao.itens, sessao.resumo()
    ctx, op, dados_r = Contexto(pl, s.geo, s.vista), s.opcoes(), s.dados.get("relatorio") or {}
    e = dict(
        capa=_e("capa", "Inter-8", 24, 30), sub=_e("sub", "Inter-6", 13, 18, cor=CINZA), h1=_e("h1", "Inter-8", 14.5, 20, spaceBefore=16, spaceAfter=6, keepWithNext=1), h2=_e("h2", "Inter-8", 11, 15, spaceBefore=9, spaceAfter=4, keepWithNext=1),
        p=_e("p", tam=9.8, ent=14.6, spaceAfter=5), s=_e("s", tam=8.6, ent=12.4, cor=CINZA), c=_e("c", "Inter-8", 8.6, 11.5), t=_e("t", tam=8.8, ent=12.4), tb=_e("tb", "Inter-6", 8.8, 12.4), par=_e("par", "Inter-8", 13, 18))
    P = lambda t, k="p": Paragraph(t, e[k])
    T = lambda t, k="t": Paragraph(_t(t), e[k])
    sit = lambda v: Paragraph(f'<font color="{COR[v]}"><b>{_t(tr(v))}</b></font>', e["t"])
    cap, f = [0], []

    def h1(t):
        cap[0] += 1
        return P(f"{cap[0]}. {_t(t)}", "h1")

    ms = {n: s.mapa(n) for n in MAPAS}
    corrigir, ensaio, aceito, recom = ([i for i in itens if i.veredito == v] for v in (CORRIGIR, ENSAIO, ACEITO, RECOMENDACAO))
    dos_mapas = lambda v: [(tr(MAPAS[n][0]), m) for n in MAPAS for m in ms[n]["cartoes"] if m["veredito"] == v]
    n_corr = len(corrigir) + len(dos_mapas(CORRIGIR))
    nums = {i.id: k for k, i in enumerate(corrigir, 1)}
    hoje = datetime.datetime.now()
    try:
        with open(pl.caminho, "rb") as a:
            marca = hashlib.sha256(a.read()).hexdigest()[:16].upper()
    except OSError:
        marca = ""

    # ---------- capa ----------
    f += [Spacer(1, 6 * mm), P(tr("Relatório técnico"), "sub"), P(tr("Análise de placa de circuito impresso"), "capa"), Spacer(1, 2 * mm), P(_t(dados_r.get("projeto") or pl.nome), "sub"), Spacer(1, 5 * mm)]
    if "geral" in imagens:
        f += [_foto(imagens["geral"], LARG), Spacer(1, 5 * mm)]
    ident = [(tr("Projeto"), dados_r.get("projeto") or pl.nome), (tr("Revisão"), dados_r.get("revisao")), (tr("Arquivo analisado"), os.path.basename(pl.caminho)), (tr("Identificação do arquivo (SHA-256)"), marca), (tr("Empresa"), op["empresa"]), (tr("Responsável técnico"), op["responsavel"]), (tr("Data de emissão"), data(hoje))]
    f.append(Table([[T(a, "tb"), T(b)] for a, b in ident if b], colWidths=[LARG * 0.36, LARG * 0.64], style=TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.5, LINHA), ("LINEABOVE", (0, 0), (-1, 0), 1.2, TINTA), ("LEFTPADDING", (0, 0), (-1, -1), 3), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("VALIGN", (0, 0), (-1, -1), "TOP")])))
    cor = COR[CORRIGIR if n_corr else OK]
    parecer = tr("Requer correção antes da fabricação") if n_corr else tr("Conforme para fabricação do protótipo")
    frase = (tr("Foram identificadas {0} não conformidades, descritas na seção de correções.", n_corr) if n_corr > 1 else tr("Foi identificada 1 não conformidade, descrita na seção de correções.")) if n_corr else tr("Nenhuma não conformidade foi identificada nas verificações deste relatório.")
    f += [Spacer(1, 6 * mm), Table([[[P(tr("<font color=\"{0}\">Parecer: {1}</font>", cor, parecer), "par"), P(frase)]]], colWidths=[LARG], style=TableStyle([("BOX", (0, 0), (-1, -1), 1.2, colors.HexColor(cor)), ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)])), PageBreak()]

    # ---------- corpo ----------
    f += [h1(tr("Objetivo e escopo")), P(tr("Este relatório apresenta a verificação do projeto da placa de circuito impresso identificada na capa, a partir do arquivo de projeto. O escopo compreende desacoplamento, caminhos de retorno, proteção contra ESD, capacidade de corrente, dissipação térmica, circuito de clock, interfaces, revisão da netlist, impedância e queda de tensão. Não fazem parte do escopo a verificação de regras de fabricação (DRC), os ensaios de laboratório e a certificação.")), h1(tr("Descrição do circuito")), P(_t(c["resumo"]))]
    if c["bons"]:
        f.append(P(tr("<b>Características positivas do projeto.</b> ") + _t(" ".join(x.rstrip(".") + "." for x in c["bons"]))))
    espes = [(tr("Dimensões"), tr("{0} × {1} mm", num(r['largura']), num(r['altura']))), (tr("Camadas de cobre"), str(r["camadas"])), (tr("Espessura da placa"), tr("{0} mm", num(r['espessura'], 2))), (tr("Espessura do cobre externo"), tr("{0} µm", num(r['cobre_um']))), (tr("Material"), r["material"]), (tr("Componentes"), str(r["pecas"])), (tr("Redes"), str(r["redes"])), (tr("Temperatura ambiente de projeto"), tr("{0} °C", num(r['ambiente'])))]
    f += [Spacer(1, 4), _tabela([[P(tr("Característica"), "c"), P(tr("Valor"), "c")]] + [[T(a, "tb"), T(maiuscula(b))] for a, b in espes if b], [LARG * 0.45, LARG * 0.55])]

    # ---------- resultado ----------
    f += [h1(tr("Resultado das verificações"))]
    linhas = [[P(x, "c") for x in (tr("Verificação"), tr("Itens"), tr("Conformes"), tr("Aceitos"), tr("Melhorias"), tr("Ensaios"), tr("A corrigir"))]]
    conta = {}
    for i in itens:
        conta.setdefault(tr(GRUPOS[i.regra]), []).append(i.veredito)
    for n, (nome, _, _) in MAPAS.items():
        conta[tr(nome)] = [m["veredito"] for m in ms[n]["cartoes"]]
    for g, v in conta.items():
        v = [x for x in v if x != NAO_SE_APLICA]
        if v:
            linhas.append([T(g, "tb"), *(T(str(x) if x else "-") for x in (len(v), v.count(OK), v.count(ACEITO), v.count(RECOMENDACAO), v.count(ENSAIO))), Paragraph(f'<font color="{COR[CORRIGIR]}"><b>{v.count(CORRIGIR)}</b></font>' if v.count(CORRIGIR) else "-", e["t"])])
    f += [_tabela(linhas, [LARG * x for x in (0.275, 0.08, 0.12, 0.125, 0.145, 0.12, 0.135)]), Spacer(1, 4),
          P(tr("Conforme: atende ao critério. Aceito: não atinge o critério geral, com justificativa técnica registrada. Melhoria: não impede a fabricação e pode ser incorporada na próxima revisão. Ensaio: verificação por medição no protótipo, com procedimento definido. A corrigir: não conformidade."), "s")]

    # ---------- correções ----------
    if n_corr:
        abre = [h1(tr("Correções necessárias"))]
        for lado, nome in (("topo", tr("face superior")), ("base", tr("face inferior"))):
            m = [i for i in corrigir if i.lado == lado and i.x is not None]
            if m:
                f.append(KeepTogether([*abre, P(tr("Localização das correções, {0}", nome), "h2"), Mapa(s, m, nums, lado, LARG), Spacer(1, 8)]))
                abre = []
        for i in corrigir:
            img = imagens.get(i.id)
            li = 60 * mm if img else 0
            campos = [(a, b) for a, b in ((tr("Resultado"), i.valor), (tr("Critério"), i.limite), (tr("Origem"), i.etiqueta), (tr("Referência"), i.fonte)) if b and i.regra != "claude"] or [(tr("Pontos"), i.valor)]
            tl = Table([[P(a, "c"), T(b)] for a, b in campos], colWidths=[20 * mm, LARG - li - 20 * mm - (10 if img else 0)], style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]))
            corpo = [P(f"{cap[0]}.{nums[i.id]} {_t(i.titulo)}", "h2"), P(_t(tr(GRUPOS[i.regra])), "s"), Spacer(1, 3), tl]
            topo = Table([[corpo, _foto(img, li)]] if img else [[corpo]], colWidths=[LARG - li, li] if img else [LARG], style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), *((("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)))]))
            f.append(KeepTogether([*abre, topo, Spacer(1, 4), P(tr("<b>Fundamentação.</b> {0}", _t(i.motivo))), P(tr("<b>Correção recomendada.</b> {0}", _t(i.conserto))), Spacer(1, 4)]))
            abre = []
        for k, (nome, m) in enumerate(dos_mapas(CORRIGIR), len(corrigir) + 1):
            f.append(KeepTogether([*abre, P(f"{cap[0]}.{k} {_t(m['titulo'])}", "h2"), P(_t(nome), "s"), P(tr("<b>Resultado.</b> {0}", _t(m['valor']))), P(tr("<b>Fundamentação.</b> {0}", _t(m['texto']))), P(tr("<b>Correção recomendada.</b> {0}", _t(m['conserto'])))]))
            abre = []

    # ---------- mapas ----------
    for n, (titulo, intro, cab) in MAPAS.items():
        m, leg = ms[n], ms[n]["legenda"]
        bloco = [h1(tr(titulo)), P(_t(tr(intro)))]
        if f"mapa:{n}" in imagens:
            bloco += [_foto(imagens[f"mapa:{n}"], LARG), Spacer(1, 3), Table([[P(_t(leg["titulo"]), "c"), T(leg["min"]), _barra(leg), T(leg["max"]), T(tr("Cinza: {0}", leg["cinza"])) if leg.get("cinza") else ""]], colWidths=[48 * mm, 15 * mm, 56 * mm, 25 * mm, LARG - 144 * mm],
                      style=TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 4)])), Spacer(1, 4)]
        bloco += [P(tr("<b>Resultado.</b> {0}", _t(m['resumo'])))] + ([P(_t(m["comentario"]))] if m["comentario"] else [])
        f += [CondPageBreak(165 * mm if f"mapa:{n}" in imagens else 50 * mm), KeepTogether(bloco)]
        cs = m["cartoes"]
        if n == "loop" and cs:
            piores = [(m2, imagens.get(f"laco:{k}")) for k, m2 in enumerate([q for q in cs if len(q["volta"]) > 1][:4])]
            fig = [[_foto(img, LARG / 2 - 8), Spacer(1, 4), T(q["titulo"], "tb"), T(q["valor"])] for q, img in piores if img]
            if fig:
                f.append(KeepTogether([P(tr("Laços de maior área (trilha em laranja, retorno em azul)"), "h2"), Table([fig[k:k + 2] + [""] * (2 - len(fig[k:k + 2])) for k in range(0, len(fig), 2)], colWidths=[LARG / 2] * 2, style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))]))
            corpo = [[T(q["titulo"], "tb"), *(T(x) for x in ((tr("{0} mm²", num(q['area'])), tr("{0} nH", num(q['ind'])), tr("{0} mm", num(q['comp'], 0)), tr("{0} µV/m", num(q['campo'], 1 if q['campo'] >= 1 else 2))) if q["area"] else ("-",) * 4)), sit(q["veredito"])] for q in cs[:30]]
            larg = [LARG * x for x in (0.35, 0.12, 0.13, 0.14, 0.13, 0.13)]
        else:
            corpo = [[T(q["titulo"], "tb"), T(q["valor"]), sit(q["veredito"])] for q in cs[:25]]
            larg = [LARG * x for x in (0.4, 0.45, 0.15)]
        if cs:
            f.append(_tabela([[P(tr(x), "c") for x in cab]] + corpo, larg))
            resto = len(cs) - len(corpo)
            if resto > 0:
                f.append(P(tr("A tabela apresenta os {0} casos mais relevantes, de um total de {1}.", len(corpo), len(cs)), "s"))
        f += [Spacer(1, 4), P(_t(m["nota"]), "s")]

    # ---------- consumo ----------
    if r["correntes"]:
        f += [CondPageBreak(60 * mm), h1(tr("Consumo por rede de alimentação")), P(tr("Soma do consumo máximo dos componentes em operação simultânea. O valor corresponde ao dimensionamento da alimentação, superior ao consumo típico."))]
        for q in r["correntes"]:
            linhas = [x for x in q["linhas"] if x["valor"] not in ("0 mA",)][:20] or q["linhas"][:3]
            f += [_tabela([[P(_t(tr("Rede {0}", q['rede'])), "c"), P(_t(q["total"]), "c"), P(tr("Origem do valor"), "c")]] + [[T(f"{x['ref']}: {x['texto']}", "tb"), T(x["valor"]), T(x["fonte"])] for x in linhas], [LARG * 0.4, LARG * 0.15, LARG * 0.45])]
            if q["externas"]:
                f.append(P(_t(tr("As cargas externas ligadas em {0} não estão incluídas.", ', '.join(q['externas']))), "s"))
            f.append(Spacer(1, 8))

    # ---------- aceitos e ensaios ----------
    ac = [(i.titulo, i.valor, i.limite, i.justificativa) for i in aceito] + [(m["titulo"], m["valor"], "", m["justificativa"]) for _, m in dos_mapas(ACEITO)]
    if ac:
        f += [CondPageBreak(50 * mm), h1(tr("Itens aceitos com justificativa técnica")), _tabela([[P(x, "c") for x in (tr("Item"), tr("Resultado"), tr("Critério"), tr("Justificativa"))]] + [[T(a, "tb"), T(b), T(x), T(j)] for a, b, x, j in ac], [LARG * 0.21, LARG * 0.21, LARG * 0.14, LARG * 0.44])]
    me = [(i.titulo, i.valor, i.motivo, i.conserto) for i in recom] + [(m["titulo"], m["valor"], m["texto"], m["conserto"]) for _, m in dos_mapas(RECOMENDACAO)]
    if me:
        f += [CondPageBreak(50 * mm), h1(tr("Melhorias para a próxima revisão")), P(tr("Os itens a seguir não impedem a fabricação: a placa funciona e os componentes operam dentro dos limites. A incorporação fica a critério do projeto.")),
              _tabela([[P(x, "c") for x in (tr("Item"), tr("Fundamentação"), tr("Alteração proposta"))]] + [[[T(a, "tb"), T(b)], T(m), T(q)] for a, b, m, q in me], [LARG * 0.27, LARG * 0.38, LARG * 0.35])]
    en = [(i.titulo, i.valor, i.motivo, i.ensaio) for i in ensaio] + [(m["titulo"], m["valor"], m["texto"], m["justificativa"]) for _, m in dos_mapas(ENSAIO)]
    if en:
        f += [CondPageBreak(50 * mm), h1(tr("Plano de ensaios do protótipo")), P(tr("As grandezas a seguir são determinadas por medição no protótipo, conforme o procedimento e o critério de aprovação indicados.")),
              _tabela([[P(x, "c") for x in (tr("Item"), tr("Fundamentação"), tr("Procedimento e critério"))]] + [[[T(a, "tb"), T(b)], T(m), T(q)] for a, b, m, q in en], [LARG * 0.27, LARG * 0.35, LARG * 0.38])]
    ok = [i for i in itens if i.veredito == OK]
    if ok:
        f += [CondPageBreak(50 * mm), h1(tr("Itens conformes"))]
        if len(ok) > 60:
            f.append(P(tr("{0} itens atendem aos critérios, distribuídos conforme a tabela da seção de resultados.", len(ok))))
        else:
            f.append(_tabela([[P(x, "c") for x in (tr("Item"), tr("Verificação"), tr("Resultado"), tr("Critério"))]] + [[T(i.titulo, "tb"), T(tr(GRUPOS[i.regra])), T(i.valor), T(i.limite)] for i in ok], [LARG * 0.25, LARG * 0.23, LARG * 0.33, LARG * 0.19]))

    # ---------- premissas ----------
    from .sessao import CAMPOS, CAMPOS_DO_TIPO, ROTULO, UNIDADE
    usados = [(tr("Temperatura ambiente"), tr("{0} °C", num(ctx.ambiente)), tr("Condição de projeto")), (tr("Espessura do cobre externo"), tr("{0} µm", num(r['cobre_um'])), tr("Informado pelo usuário") if s.dados.get("cobre_um") else tr("Empilhamento do arquivo da placa"))]
    for rede, d in sorted(s.dados["redes"].items()):
        usados += [(tr("{0} da rede {1}", tr(ROTULO[k]), rede), tr("{0} {1}", num(v['v'] / CAMPOS[k][0], 3), UNIDADE[k]), fonte(v.get("fonte")) or origem(v.get("origem", "digitado"))) for k, v in d.items() if k in CAMPOS]
    for rede, v in sorted(ctx.cat.alimentacao.items()):
        if s.dados["redes"].get(rede, {}).get("tensao"):
            continue
        if v is not None:
            usados.append((tr("Tensão da rede {0}", rede), tr("{0} V", num(v, 2)), tr("Tensão nominal indicada no nome da rede")))
        elif rede in ctx.claude.get("redes", {}):
            q = ctx.claude["redes"][rede]
            usados.append((tr("Tensão da rede {0}", rede), tr("{0} V", num(q['v'], 2)), tr("Estimativa de projeto: {0}", q['motivo'])))
    for ref in pl.pecas:
        for k in CAMPOS_DO_TIPO.get(ctx.cat.tipo[ref], []):
            v = ctx.dado_peca(ref, k)
            if v:
                usados.append((tr("{0} do {1}", tr(ROTULO[k]), ref), tr("{0} {1}", num(v[0] / CAMPOS[k][0], 3), UNIDADE[k]), v[2]))
    f += [CondPageBreak(50 * mm), h1(tr("Premissas e parâmetros de cálculo"))]
    f += [P("• " + _t(x)) for x in c["premissas"]]
    f += [Spacer(1, 3), _tabela([[P(tr("Parâmetro"), "c"), P(tr("Valor"), "c"), P(tr("Origem"), "c")]] + [[T(a, "tb"), T(b), T(maiuscula(o))] for a, b, o in usados], [LARG * 0.42, LARG * 0.16, LARG * 0.42])]
    quem = str(tr(" e ")).join(c["modelos"]) or tr("Claude")
    METODOS_ = [(tr(a), str(tr(b)).replace("(Claude, Anthropic)", f"({quem}, Anthropic)")) for a, b in METODOS]
    f += [CondPageBreak(60 * mm), h1(tr("Métodos e referências")), _tabela([[P(tr("Análise"), "c"), P(tr("Método"), "c")]] + [[T(a, "tb"), T(b)] for a, b in METODOS_], [LARG * 0.28, LARG * 0.72]), Spacer(1, 8)] + [P(_t(f"[{k}] {tr(x) if k == len(REFERENCIAS) else x}."), "s") for k, x in enumerate(REFERENCIAS, 1)]

    nome = dados_r.get("projeto") or pl.nome
    rev = tr(" · Revisão {0}", dados_r['revisao']) if dados_r.get("revisao") else ""

    def rodape(cv, n, total):
        cv.saveState()
        cv.setStrokeColor(LINHA)
        cv.setLineWidth(0.6)
        cv.setFont("Inter-6", 8)
        cv.setFillColor(CINZA)
        cv.line(18 * mm, 15 * mm, A4[0] - 18 * mm, 15 * mm)
        cv.drawString(18 * mm, 10.5 * mm, tr("Relatório técnico · {0}{1}", nome, rev))
        cv.drawRightString(A4[0] - 18 * mm, 10.5 * mm, tr("Página {0} de {1}", n, total))
        if n > 1 and op["empresa"]:
            cv.drawString(18 * mm, A4[1] - 11 * mm, op["empresa"])
        if n > 1:
            cv.drawRightString(A4[0] - 18 * mm, A4[1] - 11 * mm, data(hoje))
            cv.line(18 * mm, A4[1] - 14 * mm, A4[0] - 18 * mm, A4[1] - 14 * mm)
        cv.restoreState()

    tmp = destino + ".parcial"
    doc = BaseDocTemplate(tmp, pagesize=A4, title=tr("Relatório técnico: {0}", nome), author=op["responsavel"] or op["empresa"] or tr("Analisador de PCB"), subject=tr("Análise de placa de circuito impresso"), lang=HTML[atual()])
    doc.addPageTemplates([PageTemplate("p", [Frame(18 * mm, 19 * mm, LARG, A4[1] - 37 * mm, 0, 0, 0, 0)])])
    try:
        doc.build(f, canvasmaker=lambda *a, **k: _Paginas(*a, rodape=rodape, **k))
        os.replace(tmp, destino)
    except OSError as x:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise ErroDePdf(tr("Não foi possível salvar o PDF. Se o arquivo estiver aberto em outro programa, feche-o e tente novamente.")) from x
    return destino
