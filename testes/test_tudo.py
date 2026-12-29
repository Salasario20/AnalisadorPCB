import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from analisador import ia, nucleo  # noqa: E402
from analisador.autoteste import MINI, rodar  # noqa: E402
from analisador.cena import montar  # noqa: E402
from analisador.checagens import ATENCAO, CORRIGIR, FORA, NAO_AVALIADO, OK, capacidade  # noqa: E402
from analisador.ipc2581 import ErroDeLeitura, ler  # noqa: E402
from analisador.kicad_pcb import ler_kicad  # noqa: E402
from analisador.pecas import farads, ohms, tensao_do_nome  # noqa: E402
from analisador.pendencias import listar  # noqa: E402
from analisador.relatorio import ErroDePdf, gerar  # noqa: E402
from analisador.sessao import ErroDeValor, Sessao, ler_numero  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
PLACA = os.path.join(AQUI, "Sniffer-CAN.xml")


@pytest.fixture
def s(tmp_path):
    x = Sessao(str(tmp_path / "dados"))
    x.abrir(PLACA)
    return x


@pytest.fixture
def pronta(s, monkeypatch):
    """Placa com a análise concluída por um Claude de mentira."""
    _claude(monkeypatch)
    s.analisar()
    return s


def _claude(monkeypatch, consumo=None, revisao=None, decidir=None, datasheet=None):
    """Troca o Claude por respostas prontas e devolve a lista do que foi perguntado."""
    from analisador import analise
    vistos = []

    def falso(texto, web=False, limite=0, forte=False, grupo=""):
        vistos.append((texto, web))
        if "consumo MAXIMO" in texto:
            return json.dumps(consumo or dict(resumo="Interface CAN com USB."))
        if "engenheiro senior" in texto:
            return json.dumps(revisao or dict(achados=[], bons=[]))
        ns = re.findall(r"^(\d+)\. (.*)$", texto.split("<pontos>")[1], re.M)
        return json.dumps(dict(pontos=[dict((decidir or _aceita)(t), n=int(n)) for n, t in ns], comentarios=dict(calor="temperatura uniforme.")))

    def sem_datasheet(*a, **k):
        if datasheet is None:
            raise ia.ErroIA("Não encontrado.")
        return datasheet
    monkeypatch.setattr(analise, "chamar", falso)
    monkeypatch.setattr(ia, "ler_datasheet", sem_datasheet)
    return vistos


def _aceita(t):
    return dict(decisao="aceito", texto="o sinal opera em baixa frequência e com corrente inferior a 1 mA neste circuito.", acao="")


def item(s, regra, parte):
    return next(i for i in s.itens if i.regra == regra and parte in i.titulo)


def rede(alvo, campo, texto):
    return dict(grupo="rede", alvo=alvo, campo=campo, texto=texto)


# ---------- leitura ----------
def test_le_a_placa(s):
    p = s.placa
    assert [c.nome for c in p.cobres] == ["F.Cu", "B.Cu"] and p.espessura == 1.6
    assert p.pecas["U3"].pinos["5"] == "+3.3V" and p.pecas["U3"].valor == "TLV75533PDBV"
    assert len(p.pecas["U5"].pinos) == 48 and len(p.pecas) == 44


@pytest.mark.parametrize("nome,conteudo,trecho", [
    ("x.gbr", b"G04 teste*\n%FSLAX46Y46*%", "não é um IPC-2581"), ("x.kicad_pcb", b"(kicad_pcb (version 1))", "projeto do KiCad"),
    ("x.xml", b"<a><b></a>", "corrompido"), ("x.xml", b"<svg/>", "não é IPC-2581"), ("x.xml", b"", "não é um IPC-2581"),
    ("x.zip", b"PK\x03\x04", "compactado"), ("x.xml", b"<!DOCTYPE a [<!ENTITY b 'c'>]><IPC-2581/>", "segurança"), ("x.xml", b"<IPC-2581/>", "Step")])
def test_arquivo_errado_explica(tmp_path, nome, conteudo, trecho):
    f = tmp_path / nome
    f.write_bytes(conteudo)
    with pytest.raises(ErroDeLeitura, match=trecho):
        ler(f)


def test_polegada_uma_camada_sem_gnd(tmp_path):
    f = tmp_path / "mini.xml"
    f.write_text(MINI)
    s = Sessao(str(tmp_path / "d"))
    s.abrir(f)
    assert abs(s.placa.trilhas[0].largura - 0.254) < 1e-6
    assert item(s, "retorno", "SINAL").veredito == NAO_AVALIADO
    assert item(s, "esd", "SINAL").veredito == ATENCAO
    assert item(s, "largura", "+5V").veredito == NAO_AVALIADO
    assert any("não identificado" in p["titulo"] for p in listar(s.placa, s.geo, s.dados))
    json.dumps(montar(s.placa, s.geo))


def test_nunca_altera_a_placa(pronta, tmp_path):
    s = pronta
    antes, pasta = hashlib.sha256(open(PLACA, "rb").read()).hexdigest(), sorted(os.listdir(AQUI))
    s.salvar([rede("+3.3V", "corrente", "100")])
    gerar(s, str(tmp_path / "r.pdf"))
    assert hashlib.sha256(open(PLACA, "rb").read()).hexdigest() == antes and sorted(os.listdir(AQUI)) == pasta


# ---------- valores ----------
def test_numeros():
    assert ler_numero("3,3") == 3.3 and ler_numero("1.000,5") == 1000.5 and ler_numero(" 100 ") == 100
    for ruim in ("abc", "3,3V", "", "nan", "inf"):
        with pytest.raises(ErroDeValor):
            ler_numero(ruim)
    assert farads("4,7uF 16V") == pytest.approx(4.7e-6) and farads("22pF 50V") == pytest.approx(22e-12) and farads("4u7") == pytest.approx(4.7e-6)
    assert ohms("5K1") == 5100 and ohms("120R") == 120 and ohms("10kR") == 10000 and ohms("4.7k") == 4700
    assert tensao_do_nome("+3.3V") == 3.3 and tensao_do_nome("3V3") == 3.3 and tensao_do_nome("+5V") == 5 and tensao_do_nome("+12V") == 12
    assert tensao_do_nome("GND") is None and tensao_do_nome("Net-(D3-K1)") is None and tensao_do_nome("/USB_DP") is None


def test_valor_ruim_nao_muda_nada(s):
    antes = json.dumps(s.dados)
    with pytest.raises(ErroDeValor):
        s.salvar([rede("+5V", "tensao", "5"), rede("+3.3V", "tensao", "abc")])
    assert json.dumps(s.dados) == antes


def test_valores_ficam_guardados(s):
    s.salvar([rede("+3.3V", "corrente", "100")])
    t = Sessao(s.pasta)
    t.abrir(PLACA)
    assert t.dados["redes"]["+3.3V"]["corrente"]["v"] == pytest.approx(0.1)


# ---------- contas ----------
def test_ipc2221():
    # 1 mm, 35 µm, 10 °C: área 54,25 mil² -> 0,048 · 10^0,44 · 54,25^0,725
    assert capacidade(1, 0.035, 10) == pytest.approx(2.39, abs=0.02)
    assert capacidade(1, 0.035, 10, True) == pytest.approx(capacidade(1, 0.035, 10) / 2)


def test_regulador(s):
    i = item(s, "regulador", "U3")                                  # tensões pelo nome das redes
    assert i.veredito == OK and "231,1 °C/W" in i.motivo
    v = [rede("+5V", "tensao", "5"), rede("+3.3V", "tensao", "3,3")]
    s.salvar(v)
    i = item(s, "regulador", "U3")
    assert i.veredito == OK and i.etiqueta == "Soma dos consumos máximos" and "54 mA" in i.valor and "255 mA" in i.motivo   # 100 / (231,1 · 1,7)
    s.salvar([rede("+3.3V", "corrente", "100")])
    i = item(s, "regulador", "U3")
    assert i.veredito == OK and "64 °C" in i.valor and i.etiqueta == "Informado pelo usuário"
    s.salvar([rede("+3.3V", "corrente", "300")])
    assert item(s, "regulador", "U3").veredito == FORA
    s.salvar([rede("+3.3V", "corrente", "100"), rede("+5V", "tensao", "12")])
    assert any(i.veredito == FORA and "tensão de entrada" in i.titulo for i in s.itens)


TENSOES = [rede("+5V", "tensao", "5"), rede("+3.3V", "tensao", "3,3")]


def test_descobre_a_corrente_sozinho(s):
    assert [c["total"] for c in s.correntes()] == ["54 mA", "128 mA"]   # sem digitar nada
    s.salvar(TENSOES)
    c = {x["rede"]: x for x in s.correntes()}
    v = {l["ref"]: l["valor"] for l in c["+3.3V"]["linhas"]}
    assert set(v) == {"U5", "U2", "D2", "D4", "D5", "D6", "D7", "R6"}  # LEDs dos pinos do micro contam uma vez só
    assert v["U5"] == "19,4 mA" and v["D2"] == "8,8 mA" and v["D6"] == "15 mA"
    assert c["+3.3V"]["total"] == "54 mA" and c["+3.3V"]["externas"] == ["J3"] and not c["+3.3V"]["faltam"]
    assert {l["ref"] for l in c["+5V"]["linhas"]} == {"U2", "U3", "D1"} and c["+5V"]["total"] == "128 mA"
    assert item(s, "largura", "+3.3V").etiqueta == "Soma dos consumos máximos"
    assert not [p for p in listar(s.placa, s.geo, s.dados) if p["campo"] in ("corrente", "consumo")]


def test_peca_desconhecida_nao_e_chutada(s):
    s.placa.pecas["U5"].valor = "MICRO-XYZ"
    s.placa.pecas["U5"].encapsulamento = "LQFP-48"
    s.geo.__init__(s.placa)
    s.salvar(TENSOES)
    c = next(x for x in s.correntes() if x["rede"] == "+3.3V")
    assert "U5" in c["faltam"][0] and item(s, "largura", "+3.3V").etiqueta == "Pior caso de projeto"
    i = item(s, "regulador", "U3")
    assert i.veredito == ATENCAO and "255 mA" in i.valor
    assert any(p["alvo"] == "U5" and p["campo"] == "consumo" and p["ia"] for p in listar(s.placa, s.geo, s.dados))
    s.salvar([dict(grupo="peca", alvo="U5", campo="consumo", texto="60")])
    c = next(x for x in s.correntes() if x["rede"] == "+3.3V")
    assert not c["faltam"] and item(s, "regulador", "U3").etiqueta == "Soma dos consumos máximos"


def test_cristal_e_can(s):
    i = next(i for i in s.itens if "capacitores de carga" in i.titulo)
    assert i.veredito == NAO_AVALIADO and "16 pF" in i.valor
    s.salvar([dict(grupo="peca", alvo="Y1", campo="cl", texto="20")])
    assert next(i for i in s.itens if "capacitores de carga" in i.titulo).veredito == OK
    c = item(s, "can", "U2")
    assert c.veredito == OK and {"R5", "SW1"} <= set(c.pecas)


def test_regra_pratica_nunca_vira_fora(s):
    assert not [i for i in s.itens if i.veredito == FORA and "regra prática" in i.fonte]


def test_todo_item_se_explica(s):
    for i in s.itens:
        assert i.motivo and i.valor and i.etiqueta in ("Calculado", "Datasheet", "Informado pelo usuário", "Soma dos consumos máximos", "Pior caso de projeto")
        if i.veredito in (ATENCAO, FORA):
            assert i.conserto and i.fonte


# ---------- KiCad ----------
PCB = os.path.join(AQUI, "Sniffer-CAN.kicad_pcb")


def test_leitura_direta_igual_ao_kicad():
    """O .kicad_pcb lido direto tem de dar o mesmo que o IPC-2581 exportado pelo próprio KiCad."""
    from analisador.geometria import Geo
    from analisador.kicad_pcb import ler_kicad
    a, b = ler_kicad(PCB), ler(PLACA)
    assert (len(a.trilhas), len(a.pads), len(a.malhas), len(a.furos)) == (len(b.trilhas), len(b.pads), len(b.malhas), len(b.furos))
    assert a.redes == b.redes and a.espessura == b.espessura and not a.avisos
    limpa = lambda p: {k: v for k, v in p.pinos.items() if v and not v.lower().startswith("unconn")}
    for r, p in a.pecas.items():
        q = b.pecas[r]
        assert (p.valor, p.encapsulamento, p.lado, limpa(p)) == (q.valor, q.encapsulamento, q.lado, limpa(q)) and abs(p.x - q.x) + abs(p.y - q.y) < 0.01
    ga, gb = Geo(a).cobre, Geo(b).cobre
    assert set(ga) == set(gb)
    for k in ga:
        assert ga[k].symmetric_difference(gb[k]).area < 0.01 * gb[k].area + 0.01, k


def test_mesmos_vereditos_pelos_dois_arquivos(tmp_path):
    r = []
    for arq in (PCB, PLACA):
        s = Sessao(str(tmp_path / os.path.basename(arq)))
        s.abrir(arq)
        r.append(({(i.titulo, i.veredito) for i in s.itens}, [c["total"] for c in s.correntes()]))
        json.dumps(montar(s.placa, s.geo))
    assert r[0] == r[1]


def test_kicad_quebrado_explica(tmp_path):
    texto = open(PCB, encoding="utf-8").read()
    for nome, t, trecho in (("a", texto[:len(texto) // 2], "incompleto"), ("b", "", "não é uma placa"), ("c", "(kicad_pcb (version 1))", "camada de cobre"), ("d", "PCBNEW-BOARD", "não é uma placa")):
        f = tmp_path / f"{nome}.kicad_pcb"
        f.write_text(t, encoding="utf-8")
        with pytest.raises(ErroDeLeitura, match=trecho):
            Sessao(str(tmp_path / "d")).abrir(f)


def test_formas_do_kicad(tmp_path):
    """Peça girada, pad com canto cortado, arco, malha não preenchida, DNP e nomes repetidos."""
    from analisador.kicad_pcb import ler_kicad
    f = tmp_path / "f.kicad_pcb"
    f.write_text("""(kicad_pcb (version 20240108) (general (thickness 1.6)) (layers (0 "F.Cu" signal) (31 "B.Cu" signal) (44 "Edge.Cuts" user))
 (net 0 "") (net 1 "GND") (net 2 "/A{slash}B")
 (footprint "Lib:SOIC" (layer "B.Cu") (at 10 10 90) (attr smd dnp) (property "Reference" "U1") (property "Value" "X")
  (pad "1" smd roundrect (at 2 0 90) (size 1 2) (layers "B.Cu") (roundrect_rratio 0) (chamfer_ratio 0.2) (chamfer top_left) (net 2 "/A{slash}B")))
 (footprint "Lib:R" (layer "F.Cu") (at 5 5) (property "Reference" "R1") (property "Value" "1k") (pad "1" thru_hole circle (at 0 0) (size 2 2) (drill 1) (layers "*.Cu") (net 1 "GND")))
 (footprint "Lib:R" (layer "F.Cu") (at 7 5) (property "Reference" "R1") (property "Value" "1k") (pad "1" smd rect (at 0 0) (size 1 1) (layers "F.Cu") (net 1 "GND")))
 (gr_line (start 0 0) (end 20 0) (stroke (width 0.1) (type solid)) (layer "Edge.Cuts")) (gr_line (start 20 20) (end 20 0) (layer "Edge.Cuts"))
 (gr_line (start 20 20) (end 0 20) (layer "Edge.Cuts")) (gr_line (start 0 0) (end 0 20) (layer "Edge.Cuts")) (gr_circle (center 15 15) (end 16 15) (layer "Edge.Cuts"))
 (arc (start 0 5) (mid 5 0) (end 10 5) (width 0.2) (layer "F.Cu") (net 1))
 (zone (net 1) (net_name "GND") (layer "F.Cu") (polygon (pts (xy 0 0) (xy 1 0) (xy 1 1)))))""", encoding="utf-8")
    p = ler_kicad(str(f))
    u = p.pads_de("U1")[0]
    assert (round(u.x, 6), round(u.y, 6)) == (10, -8) and u.rede == "/A/B" and u.camada == "B.Cu" and len(u.contorno) == 5
    assert not p.pecas["U1"].montada and "R1#2" in p.pecas and len(p.pads_de("R1")) == 2
    assert abs(sum(((t.x1 - t.x2) ** 2 + (t.y1 - t.y2) ** 2) ** .5 for t in p.trilhas) - 3.14159 * 5) < 0.05
    assert max(t.y1 for t in p.trilhas) > -0.02                       # o arco sobe até y = 0
    assert len(p.contorno) == 4 and len(p.recortes) == 1 and any("aperte B" in a for a in p.avisos)


def _bin(cor=1):
    return b"M3D1" + bytes([cor]) * 60


def _zip(caminho, **nomes):
    import zipfile
    with zipfile.ZipFile(caminho, "w") as z:
        z.writestr("indice.json", json.dumps({k: str(i) for i, k in enumerate(nomes)}))
        for i, v in enumerate(nomes.values()):
            z.writestr(str(i), v)
    return str(caminho)


def test_pecas_3d(tmp_path):
    """Biblioteca embutida primeiro na tela, STEP do projeto convertido uma vez só, e a pasta do projeto intacta."""
    from analisador.modelos import Biblioteca, Modelos
    assert Biblioteca.chave("Resistor_SMD.3dshapes/R_0603.wrl") == "resistor_smd/r_0603" == Biblioteca.chave("Resistor_SMD.3dshapes\\R_0603.STEP")
    proj, dados, tela = tmp_path / "Placa çã #1", tmp_path / "d", tmp_path / "t"
    (proj / "3dmodels").mkdir(parents=True)
    tela.mkdir()
    pcb = proj / "p.kicad_pcb"
    pcb.write_text(open(PCB, encoding="utf-8").read(), encoding="utf-8")
    (proj / "3dmodels" / "USB_C_Receptacle_HRO_TYPE-C-31-M-12.step").write_text("ISO-10303-21;")
    antes = {p: p.stat().st_mtime_ns for p in proj.rglob("*")}
    placa = ler_kicad(str(pcb))
    bib = _zip(tmp_path / "b.zip", **{"resistor_smd/r_1206_3216metric": _bin(1), "capacitor_smd/c_1206_3216metric": _bin(2)})
    m = Modelos(str(dados), str(tela), bib, [])
    r = m.preparar(placa)
    assert len(r["prontos"]) == 2 and len(r["converter"]) == 1 and r["converter"][0]["url"].startswith("file:///") and "%231" in r["converter"][0]["url"]
    assert {u["ref"][0] for u in r["usos"]} == {"R", "C", "J"}
    b = Biblioteca(_zip(tmp_path / "n.zip", **{"connector_pinheader_2.54mm/pinheader_1x05_p2.54mm_vertical": _bin(), "resistor_smd/r_0603_1608metric": _bin(2)}))
    assert b.do_encapsulamento("PinHeader_1x05_P2.54mm_Vertical") and b.do_encapsulamento("R_0603_1608Metric_Pad0.98x0.95mm_HandSolder") and not b.do_encapsulamento("R_0603")
    ch = r["converter"][0]["chave"]
    m.guardar("../fora", _bin(3))
    m.guardar(ch, b"lixo")
    assert not (dados / "pecas3d").exists()
    m.guardar(ch, _bin(3))
    r = Modelos(str(dados), str(tela), bib, []).preparar(placa)
    assert len(r["prontos"]) == 3 and not r["converter"]
    assert {p: p.stat().st_mtime_ns for p in proj.rglob("*")} == antes
    # KiCad instalado: mostra a peça da biblioteca já e troca pela da pessoa depois
    k = tmp_path / "KiCad" / "10.0" / "3dmodels" / "Resistor_SMD.3dshapes"
    k.mkdir(parents=True)
    (k / "R_1206_3216Metric.step").write_text("ISO")
    r = Modelos(str(tmp_path / "d2"), str(tela), bib, [str(k.parent)]).preparar(placa)
    assert len(r["converter"]) == 2 and len(r["prontos"]) == 2


def test_peca_3d_nao_busca_na_rede(tmp_path):
    from analisador.modelos import Modelos
    m = Modelos(str(tmp_path), str(tmp_path), "nada.zip", [])
    for c in ("\\\\servidor\\x\\a.step", "//servidor/a.step", "http://x/a.step", "kicad-embed://a.step", "${NAO_EXISTE}/a.step"):
        assert m._achar(c, str(tmp_path), [])[0] is None


# ---------- mapas ----------
def _placa_teste(tmp_path, corpo, nome="m"):
    f = tmp_path / f"{nome}.kicad_pcb"
    f.write_text("""(kicad_pcb (version 20240108) (general (thickness 1.6)) (layers (0 "F.Cu" signal) (31 "B.Cu" signal))
      (net 0 "") (net 1 "GND") (net 2 "+5V") (net 3 "/CLK")
      (gr_rect (start 0 0) (end 60 40) (stroke (width 0.1) (type solid)) (fill none) (layer "Edge.Cuts"))""" + corpo + ")", encoding="utf-8")
    from analisador.geometria import Geo
    p = ler_kicad(str(f))
    return p, Geo(p)


def _pad(n, x, y, net, nome):
    return f'(pad "{n}" smd rect (at {x} {y}) (size 1 1) (layers "F.Cu") (net {net} "{nome}"))'


def _z_numerica(w, folga, h, er, plano=True, p=0.05):
    """Resolve o campo elétrico no corte da placa (diferenças finitas) e tira a impedância: Z = 1/(c·√(C·C_ar))."""
    import numpy as np
    from analisador import mapas
    nx, lado, topo = round(14 * max(w, 1) / p), round(h / p), round(6 / p)
    ny = lado + topo
    x = (np.arange(nx) - nx / 2 + .5) * p
    metal = np.zeros((ny, nx), int)
    metal[lado, np.abs(x) < w / 2] = 1
    if folga:
        metal[lado, np.abs(x) > w / 2 + folga] = 2
    if plano:
        metal[0] = 2
    cs = []
    for e in (er, 1.0):
        eps = np.where(np.arange(ny) < lado, e, 1.0)[:, None] * np.ones((1, nx))
        ids = np.arange(nx * ny).reshape(ny, nx)
        gv = 2 * eps[:-1] * eps[1:] / (eps[:-1] + eps[1:])
        gh = eps[:, 1:].copy()
        gh[lado] = (e + 1) / 2                                  # a linha da trilha fica bem na divisa
        a = np.concatenate([ids[:-1].ravel(), ids[:, :-1].ravel()])
        b = np.concatenate([ids[1:].ravel(), ids[:, 1:].ravel()])
        g = np.concatenate([gv.ravel(), gh.ravel()])
        m = metal.ravel()
        v = nucleo.resolver(nx * ny, a, b, g, np.where(m > 0, 1e7, 0.0), np.where(m == 1, 1e7, 0.0), 1e-9, 8000)
        cs.append((g * (v[a] - v[b]) ** 2).sum() * 8.854e-12)
    return 1 / (2.998e8 * (cs[0] * cs[1]) ** .5)


def test_formulas_de_impedancia():
    """As fórmulas contra o campo elétrico resolvido numericamente, e contra 50 Ω conhecidos em FR4."""
    from analisador.mapas import z_coplanar, z_microstrip
    assert z_microstrip(3.0, 1.6, 4.5)[0] == pytest.approx(50, abs=1.5)
    assert z_microstrip(0.37, 0.2, 4.5)[0] == pytest.approx(50, abs=2)
    for w, folga, h in ((1.0, None, 0.8), (0.5, None, 1.5), (0.8, 0.2, 0.8), (0.3, 0.3, 1.5)):
        f = min(z_coplanar(w, folga, h, 4.5), z_microstrip(w, h, 4.5))[0] if folga else z_microstrip(w, h, 4.5)[0]
        n = _z_numerica(w, folga, h, 4.5)
        print(w, folga, h, round(f, 1), round(n, 1))
        assert f == pytest.approx(n, rel=0.12)


def test_queda_de_tensao_bate_com_ohm(tmp_path):
    """Trilha reta de 40 mm x 0,5 mm x 35 µm: R = ρL/A = 39,3 mΩ."""
    from analisador import mapas
    from analisador.checagens import Contexto
    for ang, (x2, y2) in enumerate(((50, 20), (10 + 28.284, 5 + 28.284))):
        y1 = 20 if ang == 0 else 5
        p, g = _placa_teste(tmp_path, f"""(segment (start 10 {y1}) (end {x2} {y2}) (width 0.5) (layer "F.Cu") (net 2))
          (footprint "Conn:X" (layer "F.Cu") (at 10 {y1}) (property "Reference" "J1") (property "Value" "x") {_pad(1, 0, 0, 2, "+5V")} {_pad(2, 0, 3, 1, "GND")})
          (footprint "Package_SO:SO" (layer "F.Cu") (at {x2} {y2}) (property "Reference" "U1") (property "Value" "ABC") {_pad(1, 0, 0, 2, "+5V")} {_pad(2, 0, 3, 1, "GND")})""", f"q{ang}")
        ctx = Contexto(p, g, dict(ambiente=25, redes={}, pecas=dict(U1=dict(consumo=dict(v=1.0)))))
        v = mapas._queda_da_rede(ctx, "+5V")[3]["U1"]
        assert v == pytest.approx(1.72e-8 * 39.2e-3 / (0.5e-3 * 35e-6), rel=0.05)


def test_resistencia_nao_depende_da_inclinacao():
    """Antes da 0.8.0, a trilha inclinada virava uma escada na grade e a resistência saía até duas vezes maior."""
    import numpy as np
    from shapely.affinity import rotate
    from shapely.geometry import LineString, Point
    from analisador import mapas
    g = mapas.Grade(-1, -1, 31, 31, 0.2)
    for w in (0.15, 0.25, 0.5, 1.0):
        for ang in (0, 17, 30, 45, 90):
            gira = lambda f: rotate(f, ang, origin=(15, 15))
            a = gira(LineString([(5, 15.03), (25, 15.03)]).buffer(w / 2, cap_style="flat"))
            c = g.cobertura(a)
            assert c.sum() * g.p ** 2 == pytest.approx(20 * w, rel=1e-6)
            i, j, cond = mapas._ligacoes(*g.divisas(a), c > 0)
            # 1 A entra em toda a largura numa ponta e sai na outra
            xy = np.stack(np.meshgrid(np.arange(g.nx), np.arange(g.ny)), -1).reshape(-1, 2) * g.p - 1 + g.p / 2
            k = np.radians(ang)
            u = (xy - 15) @ [np.cos(k), np.sin(k)]
            preso, fonte = np.where((u < -8) & (c.ravel() > 0), 1e6, 0.0), np.where((u > 8) & (c.ravel() > 0), c.ravel(), 0.0)
            v = nucleo.resolver(c.size, i, j, cond, preso, fonte / fonte.sum(), 1e-10, 20000)
            no = lambda d: v[int(np.argmin(np.hypot(*(xy - np.array(gira(Point(15 + d, 15.03)).coords[0])).T) + np.where(c.ravel() > 0.3 * min(1, w / g.p), 0, 9)))]
            r = no(6) - no(-6)
            assert r == pytest.approx(12 / w, rel=0.035), (w, ang, r * w / 12)


def test_calor_conserva_energia(tmp_path):
    """Todo o calor que entra tem de sair para o ar, e peça sem consumo não esquenta nada."""
    import numpy as np
    from analisador import mapas
    n = 40
    a, b, g = mapas._ligacoes(np.full((n, n - 1), 5e-3), np.full((n - 1, n), 5e-3))
    fonte = np.zeros(n * n)
    fonte[n * 20 + 20] = 0.5
    perda = np.full(n * n, 20 * 1e-6)
    t = nucleo.resolver(n * n, a, b, g, perda, fonte)
    assert (t * perda).sum() == pytest.approx(0.5, rel=1e-4) and t.argmax() == n * 20 + 20
    s = Sessao(str(tmp_path / "d"))
    s.abrir(PCB)
    r = s.mapa("calor")
    assert 35 < r["pico"]["t"] < 60 and r["cartoes"][0]["id"] == "U2" and 0.5 < r["total"] < 0.8
    s.salvar([dict(grupo="placa", alvo="", campo="ambiente", texto="45")])
    assert s.mapa("calor")["pico"]["t"] == pytest.approx(r["pico"]["t"] + 20, abs=0.1)


def test_volta_contorna_a_fenda(tmp_path):
    """Um corte no GND embaixo da trilha obriga a volta a contornar: o laço e a indutância crescem."""
    from analisador import mapas
    from analisador.checagens import Contexto
    peca = lambda r, x: f"""(footprint "Package_SO:SO" (layer "F.Cu") (at {x} 20) (property "Reference" "{r}") (property "Value" "ABC") {_pad(1, 0, 0, 3, "/CLK")} {_pad(2, 0, 3, 1, "GND")})"""
    base = peca("U1", 10) + peca("U2", 50) + """(segment (start 10 20) (end 50 20) (width 0.3) (layer "F.Cu") (net 3))"""
    zona = lambda pts: f"""(zone (net 1) (net_name "GND") (layer "B.Cu") (filled_polygon (layer "B.Cu") (pts {" ".join(f"(xy {a} {b})" for a, b in pts)})))"""
    inteiro = zona([(1, 1), (59, 1), (59, 39), (1, 39)])
    cortado = zona([(1, 1), (59, 1), (59, 39), (31, 39), (31, 12), (29, 12), (29, 39), (1, 39)])
    r = []
    for k, z in enumerate((inteiro, cortado)):
        p, g = _placa_teste(tmp_path, base + z, f"v{k}")
        r.append(next(c for c in mapas.loop(Contexto(p, g, dict(ambiente=25, redes={}, pecas={})))["cartoes"] if c["id"] == "/CLK"))
    assert r[0]["area"] == pytest.approx(40 * 1.51, rel=0.1)                       # trilha x espessura do FR4
    assert r[1]["area"] > r[0]["area"] * 1.2 and r[1]["ind"] > r[0]["ind"]
    assert max(y for _, y in r[1]["volta"]) > -12.6 > max(y for _, y in r[0]["volta"])     # passou por cima do corte


# ---------- PDF ----------
def test_pdf_nao_escreve_em_cima(pronta, tmp_path):
    s = pronta
    outro = tmp_path / "placa.kicad_pcb.pdf"
    outro.write_bytes(b"(kicad_pcb)")
    with pytest.raises(ErroDePdf):
        gerar(s, str(outro))
    assert outro.read_bytes() == b"(kicad_pcb)"
    d = gerar(s, str(tmp_path / "rel"))
    assert d.endswith(".pdf") and open(d, "rb").read(5) == b"%PDF-"


# ---------- Claude ----------
AJUDA = "--tools --strict-mcp-config --setting-sources --output-format --system-prompt --no-session-persistence --restricted --disable-slash-commands"


def executavel(pasta, codigo):
    """Grava um 'claude' que roda o código dado. O Windows não executa arquivo com #!, então lá sai um .exe de verdade,
    montado como o pip monta os dele: lançador + caminho do Python + zip com o código."""
    if sys.platform != "win32":
        f = pasta / "claude"
        f.write_text(f"#!{sys.executable}\n{codigo}", encoding="utf-8")
        f.chmod(f.stat().st_mode | stat.S_IEXEC)
        return str(f)
    import io
    import zipfile
    from pip._vendor import distlib
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as arq:
        arq.writestr("__main__.py", codigo)
    f = pasta / "claude.exe"
    f.write_bytes((Path(distlib.__file__).parent / "t64.exe").read_bytes() + f'#!"{sys.executable}"\r\n'.encode() + z.getvalue())
    return str(f)


def falso(tmp_path, monkeypatch, resposta, ajuda=AJUDA, logado=True, erro=False):
    """Um 'claude' de mentira que grava como foi chamado."""
    f = executavel(tmp_path, f"""import sys, json, os
sys.stdin.reconfigure(encoding='utf-8'); sys.stdout.reconfigure(encoding='utf-8')
a = sys.argv[1:]
if a == ['--help']: print({ajuda!r}); sys.exit()
if a[:2] == ['auth', 'status']: print(json.dumps(dict(loggedIn={logado}))); sys.exit(0 if {logado} else 1)
json.dump(dict(args=a, entrada=sys.stdin.read(), pasta=os.listdir('.')), open({str(tmp_path / 'chamada.json')!r}, 'w'))
print(json.dumps(dict(type='result', is_error={erro}, result={resposta!r})))
""")
    monkeypatch.setattr(ia, "achar", lambda: f)
    return lambda: json.loads((tmp_path / "chamada.json").read_text())


def test_conversa_sem_ferramentas(s, tmp_path, monkeypatch):
    ver = falso(tmp_path, monkeypatch, "Porque sim.")
    assert ia.situacao()["estado"] == "pronto"
    assert ia.perguntar("Por quê?", s.contexto_ia()) == "Porque sim."
    c = ver()
    assert c["args"][c["args"].index("--tools") + 1] == "" and "--strict-mcp-config" in c["args"] and "--restricted" in c["args"]
    assert not re.search(r"Bash|Edit|Write|dangerously|bypass", " ".join(c["args"])) and c["pasta"] == []
    assert "Por quê?" in c["entrada"] and "Por quê?" not in " ".join(c["args"])


def test_busca_na_web_nao_leva_a_placa(tmp_path, monkeypatch):
    monkeypatch.setattr(ia, "baixar_pdf", lambda u, d: False)
    ver = falso(tmp_path, monkeypatch, json.dumps(dict(campos=[dict(campo="tjmax", valor=125, pagina=4, trecho="125", url="https://x.com/a.pdf")])))
    r = ia.ler_datasheet("TLV75533PDBV", "SOT-23-5", ["tjmax"])
    c = ver()
    assert c["args"][c["args"].index("--tools") + 1] == "WebSearch,WebFetch"
    assert "Sniffer" not in c["entrada"] and r[0]["fonte"].startswith("datasheet em https://x.com") and "/USB" not in c["entrada"] and r[0]["conferido"] is False


def test_datasheet_confere_o_trecho(tmp_path, monkeypatch):
    from reportlab.pdfgen import canvas
    pdf = tmp_path / "d.pdf"
    cv = canvas.Canvas(str(pdf))
    for n in range(12):
        cv.drawString(50, 780 - n * 20, "Thermal information junction-to-ambient text for padding")
    cv.drawString(50, 400, "RthJA Junction-to-ambient 231.1 C/W")
    cv.save()
    falso(tmp_path, monkeypatch, "```json\n" + json.dumps(dict(campos=[
        dict(campo="theta", valor=231.1, pagina=1, trecho="Junction-to-ambient 231.1"), dict(campo="tjmax", valor=150, pagina=1, trecho="TJ max 150"), dict(campo="cl", valor=1), dict(campo="imax", valor="x")])) + "\n```")
    r = {c["campo"]: c["conferido"] for c in ia.ler_datasheet("TLV", "SOT", ["theta", "tjmax", "imax"], str(pdf))}
    assert r == {"theta": True, "tjmax": False}


def test_web_so_vale_o_que_esta_no_pdf(tmp_path, monkeypatch):
    from reportlab.pdfgen import canvas

    def baixa(url, destino):
        cv = canvas.Canvas(destino)
        for n in range(12):
            cv.drawString(50, 780 - n * 20, "Supply current electrical characteristics text for padding")
        cv.showPage()
        cv.drawString(50, 400, "IDD supply current max 42 mA")
        cv.save()
        return True
    monkeypatch.setattr(ia, "baixar_pdf", baixa)
    falso(tmp_path, monkeypatch, json.dumps(dict(campos=[dict(campo="consumo", valor=42, pagina=9, trecho="supply current max 42", url="https://x.com/a.pdf"),
                                                         dict(campo="tjmax", valor=125, pagina=1, trecho="junction max 125 C", url="https://x.com/a.pdf")])))
    r = {c["campo"]: c for c in ia.ler_datasheet("X1", "SO-8", ["consumo", "tjmax"])}
    assert r["consumo"]["conferido"] and r["consumo"]["fonte"].endswith("pág. 2")     # página errada é corrigida
    assert not r["tjmax"]["conferido"]
    assert ia._conferir(12, "current 125 mA max", 1, {1: ia._limpa("current 125 mA max")}) is None   # 12 não é 125


def test_download_so_de_endereco_publico(monkeypatch):
    for u in ("http://x.com/a.pdf", "https://127.0.0.1/a.pdf", "https://192.168.0.1/a", "https://localhost/a", "file:///etc/passwd", "https://x.com:8443/a", ""):
        assert not ia._url_publica(u), u


def test_biblioteca_vale_para_a_proxima_placa(s, tmp_path):
    s.placa.pecas["U5"].valor = "MICRO-XYZ"
    s.salvar([dict(grupo="peca", alvo="U5", campo="consumo", texto="42", origem="lido pelo Claude", fonte="pág. 2")])
    t = Sessao(s.pasta)
    b = t._biblioteca()
    assert b["micro-xyz|lqfp-48_7x7mm_p0.5mm"]["consumo"]["v"] == pytest.approx(0.042)
    s.salvar([dict(grupo="peca", alvo="U2", campo="consumo", texto="50")])
    assert len(t._biblioteca()) == 1                                  # o digitado é só desta placa


def test_claude_velho_ou_deslogado(tmp_path, monkeypatch):
    falso(tmp_path, monkeypatch, "oi", ajuda="--output-format")
    assert ia.situacao()["estado"] == "antigo"
    with pytest.raises(ia.ErroIA):
        ia.chamar("oi")
    falso(tmp_path, monkeypatch, "oi", logado=False)
    assert ia.situacao()["estado"] == "deslogado"
    monkeypatch.setattr(ia, "achar", lambda: None)
    assert ia.situacao()["estado"] == "ausente"


def test_autoteste():
    assert rodar() == 0


def test_nao_confunde_com_o_aplicativo(monkeypatch, tmp_path):
    assert ia._eh_o_aplicativo("C:\\Users\\x\\AppData\\Local\\Microsoft\\WindowsApps\\claude.exe")
    assert ia._eh_o_aplicativo("C:\\Users\\x\\AppData\\Local\\AnthropicClaude\\claude.exe")
    assert not ia._eh_o_aplicativo("C:\\Users\\x\\.local\\bin\\claude.exe")


def test_terminal_do_windows(monkeypatch):
    """Só comandos oficiais, numa janela visível, sem passar por nenhuma senha."""
    chamadas = []
    monkeypatch.setattr(ia.sys, "platform", "win32")
    monkeypatch.setattr(ia, "achar", lambda: "C:\\Users\\D'Avila\\.local\\bin\\claude.exe")
    monkeypatch.setattr(ia.subprocess, "Popen", lambda a, **k: chamadas.append((a, k)))
    for acao in ia.ACOES:
        ia.abrir_terminal(acao)
    ps = [a[-1] for a, _ in chamadas]
    assert "irm https://claude.ai/install.ps1 | iex" in ps[0] and "auth login" in ps[0]
    assert "'C:\\Users\\D''Avila\\.local\\bin\\claude.exe' auth login" in ps[1] and "--console" in ps[2] and " update" in ps[3]
    assert all(k == {"creationflags": 0x10} for _, k in chamadas)
    with pytest.raises(ia.ErroIA):
        ia.abrir_terminal("apagar tudo")


def test_limite_do_plano_explica(tmp_path, monkeypatch):
    falso(tmp_path, monkeypatch, "You have hit your usage limit", erro=True)
    with pytest.raises(ia.ErroIA, match="limite de uso"):
        ia.testar()


def test_claude_que_nao_responde_nao_prende(tmp_path, monkeypatch):
    import time
    f = executavel(tmp_path, f"""import sys, subprocess, time
if sys.argv[1:] == ['--help']: print({AJUDA!r}); sys.exit()
subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(20)']); time.sleep(20)
""")
    monkeypatch.setattr(ia, "achar", lambda: f)
    t = time.time()
    with pytest.raises(ia.ErroIA, match="tempo de resposta"):
        ia.chamar("oi", limite=2)
    assert time.time() - t < 8


# ---------- outros programas ----------
EAGLE = """<?xml version="1.0"?><eagle version="9.6.2"><drawing><layers><layer number="1" name="Top"/><layer number="16" name="Bottom"/></layers><board>
<plain><wire x1="0" y1="0" x2="30" y2="0" width="0" layer="20"/><wire x1="30" y1="0" x2="30" y2="20" width="0" layer="20"/><wire x1="30" y1="20" x2="0" y2="20" width="0" layer="20"/><wire x1="0" y1="20" x2="0" y2="0" width="0" layer="20"/></plain>
<libraries><library name="l"><packages>
<package name="C0603"><smd name="1" x="-0.8" y="0" dx="0.8" dy="0.9" layer="1"/><smd name="2" x="0.8" y="0" dx="0.8" dy="0.9" layer="1"/></package>
<package name="SOT23"><smd name="1" x="-1" y="-1" dx="0.6" dy="0.7" layer="1"/><smd name="2" x="1" y="-1" dx="0.6" dy="0.7" layer="1"/><smd name="3" x="0" y="1" dx="0.6" dy="0.7" layer="1"/></package></packages></library></libraries>
<designrules name="d"><param name="layerSetup" value="(1*16)"/><param name="mtCopper" value="0.035mm 0.035mm"/><param name="mtIsolate" value="1.5mm"/></designrules>
<elements><element name="C1" library="l" package="C0603" value="100nF" x="10" y="10" rot="R90"/><element name="U1" library="l" package="SOT23" value="XYZ123" x="20" y="10"/></elements>
<signals><signal name="GND"><contactref element="C1" pad="2"/><contactref element="U1" pad="1"/><polygon width="0.2" layer="16" isolate="0.3"><vertex x="0" y="0"/><vertex x="30" y="0"/><vertex x="30" y="20"/><vertex x="0" y="20"/></polygon><via x="15" y="5" extent="1-16" drill="0.3" diameter="0.6"/></signal>
<signal name="VDD_3V3"><contactref element="C1" pad="1"/><contactref element="U1" pad="3"/><wire x1="10" y1="9.2" x2="20" y2="11" width="0.3" layer="1"/></signal></signals></board></drawing></eagle>"""


def test_eagle(tmp_path):
    from analisador.abrir import abrir_placa
    f = tmp_path / "placa.brd"
    f.write_text(EAGLE)
    p = abrir_placa(str(f), str(tmp_path))
    assert p.pecas["U1"].pinos == {"1": "GND", "2": "", "3": "VDD_3V3"} or p.pecas["U1"].pinos == {"1": "GND", "3": "VDD_3V3"}
    c1 = {q.pino: (round(q.x, 2), round(q.y, 2)) for q in p.pads_de("C1")}
    assert c1 == {"1": (10, 9.2), "2": (10, 10.8)}, "girar 90 graus no Eagle é anti-horário"
    assert any(m.camada == p.cobres[-1].nome for m in p.malhas_da("GND")), "a malha tem de vir preenchida"


def test_abre_projeto_zip_e_explica_o_que_nao_da(tmp_path):
    import zipfile
    from analisador.abrir import abrir_placa
    b = tmp_path / "p.brd"
    b.write_text(EAGLE)
    with zipfile.ZipFile(tmp_path / "projeto.zip", "w") as z:
        z.write(b, "pasta/../../fora.brd")
    fora = tmp_path / "t"
    fora.mkdir()
    p = abrir_placa(str(tmp_path / "projeto.zip"), str(fora))
    assert "U1" in p.pecas and [q.name for q in fora.rglob("*") if q.is_file()] == ["fora.brd"], "o caminho de dentro do zip não pode escapar da pasta"
    for nome, bruto, diz in (("a.gtl", b"G04 x*%FSLAX46Y46*%", "Gerber"), ("b.brd", b"\x10\x00abc", "Eagle antigo"), ("c.PcbDoc", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1xx", "PcbDoc|ler"),
                             ("d.kicad_pcb", b"(kicad_pcb (version 2024", "ler|incompleto|corromp"), ("e.tgz", b"\x1f\x8bnada", "ODB"), ("sub/f.kicad_pro", b"{}", "não achei")):
        f = tmp_path / nome
        f.parent.mkdir(exist_ok=True)
        f.write_bytes(bruto)
        with pytest.raises(ErroDeLeitura, match=diz):
            abrir_placa(str(f), str(fora))


def test_plano_sem_rede_no_arquivo():
    from analisador.malhas import dar_rede
    from analisador.modelo import Camada, Furo, Malha, Placa
    q = [(0, 0), (20, 0), (20, 20), (0, 20)]
    furos = [Furo(x, 5, .3, "VIA", "GND") for x in (3, 6, 9)] + [Furo(15, 15, .3, "VIA", "SINAL")]
    p = Placa("x", "x", [Camada("L2", "cobre", .035)], 1.6, q, [], [], [Malha("L2", "", q, [[(14, 14), (16, 14), (16, 16), (14, 16)]])], furos, {}, [])
    assert dar_rede(p) and p.malhas[0].rede == "GND"


def test_tensao_pelo_nome_da_rede():
    for nome, v in (("VDD_3V3", 3.3), ("VCC_1V8_IO", 1.8), ("P3V3", 3.3), ("P3P3V", 3.3), ("P1V05_PCH", 1.05), ("PG_3V3", None), ("3V3_EN", None), ("GPIO_12", None), ("VBUS3V", None)):
        assert tensao_do_nome(nome) == v, nome


# ---------- análise do Claude ----------
def test_analise_so_aceita_o_que_existe_na_placa(s, monkeypatch):
    s.placa.pecas["U5"].valor = "CI-INTERNO-77"
    s.recalcular()
    v = _claude(monkeypatch, dict(
        resumo="sniffer de CAN.", pecas=[dict(ref="U5", tipo="micro", codigo="STM32G0B1<script>", funcao="micro"), dict(ref="U99", tipo="ci")],
        consumos=[dict(ref="U5", rede="+3.3V", ma=40, motivo="64 MHz"), dict(ref="U99", rede="+3.3V", ma=9), dict(ref="U5", rede="+99V", ma=9), dict(ref="U5", rede="+5V", ma=9), dict(ref="U2", rede="+5V", ma=-4)],
        redes=[dict(rede="+3.3V", volts=9), dict(rede="FALSA", volts=2)]),
        dict(achados=[dict(titulo="reset sem capacitor", certeza="alta", texto="t", conserto="c", pecas=["U5", "ZZ"], redes=["/NRST"]), dict(titulo="fantasma", texto="t", pecas=["ZZ"])]),
        lambda t: dict(decisao="corrigir", texto="o pino está sem filtro.", acao="adicionar 100 nF.") if "Reset" in t else _aceita(t))
    s.analisar()
    c = s.dados["claude"]
    assert set(c["consumos"]) == {"U5"} and set(c["consumos"]["U5"]) == {"+3.3V"} and set(c["redes"]) == {"+3.3V"} and "<" not in c["pecas"]["U5"]["codigo"]
    tres = next(x for x in s.resumo()["correntes"] if x["rede"] == "+3.3V")
    assert any(li["ref"] == "U5" and li["fonte"].startswith("Estimativa de projeto") for li in tres["linhas"])
    meus = [i for i in s.itens if i.regra == "claude"]
    assert [i.titulo for i in meus] == ["Reset sem capacitor"] and meus[0].veredito == CORRIGIR and meus[0].pecas == ["U5"] and meus[0].conserto == "Adicionar 100 nF."
    assert not any(web for _, web in v), "a análise da placa não usa internet"
    assert "CI-INTERNO-77" in v[0][0] and "Sniffer de CAN." in v[1][0]
    s.salvar([dict(grupo="peca", alvo="U5", campo="consumo", texto="12")])          # o informado vale mais que a estimativa
    tres = next(x for x in s.resumo()["correntes"] if x["rede"] == "+3.3V")
    assert next(li for li in tres["linhas"] if li["ref"] == "U5")["valor"] == "12 mA"


def test_nao_sobra_ponto_em_aberto(pronta):
    assert pronta.claude()["pronta"] and not pronta._pontos()
    assert {i.veredito for i in pronta.itens} <= {"Corrigir", "Ensaio", "Aceito", "Conforme", "Não se aplica"}
    assert all(i.justificativa for i in pronta.itens if i.veredito == "Aceito")


def test_decisao_fraca_ou_ausente_vira_ensaio(s, monkeypatch):
    """Aceite sem fundamento, descarte de medida e ponto esquecido não podem limpar o relatório."""
    for d in (dict(decisao="aceito", texto="ok"), dict(decisao="descartar", texto="não é nada disso aqui, pode ignorar este ponto"), dict(decisao="???")):
        s.dados.pop("claude", None)
        s.recalcular()
        _claude(monkeypatch, decidir=lambda t, d=d: d)
        s.analisar()
        e = [i for i in s.itens if i.veredito == "Ensaio"]
        assert e and all(i.ensaio for i in e) and not any(i.veredito == "Aceito" for i in s.itens)


def test_estimativa_acima_do_limite_nao_pode_ser_aceita(s, monkeypatch):
    s.placa.pecas["U5"].valor = "CI-INTERNO-77"
    s.recalcular()
    _claude(monkeypatch, dict(resumo="r", consumos=[dict(ref="U5", rede="+3.3V", ma=2000, motivo="absurdo")]))
    s.analisar()
    assert item(s, "regulador", "U3").veredito == "Ensaio"
    # o mesmo número informado pela pessoa ultrapassa o datasheet: correção, sem passar por julgamento
    s.salvar([dict(grupo="peca", alvo="U5", campo="consumo", texto="2000")])
    assert item(s, "regulador", "U3").veredito == CORRIGIR


def test_analise_guardada_retomada_e_vencida(s, monkeypatch):
    v = _claude(monkeypatch)
    passos = []
    s.analisar(passos.append)
    assert passos[0]["resta"] > 30 and passos[-1]["resta"] == 0 and all(e["estado"] == "feito" for e in passos[-1]["etapas"])
    assert 0 < s.opcoes()["ritmos"]["opus"] < 1.2, "a previsão aprende com o tempo medido"
    outra = Sessao(s.pasta)
    outra.abrir(PLACA)
    assert outra.claude()["pronta"]
    del v[:]
    del outra.dados["claude"]["decisoes"]
    outra.recalcular()
    outra.analisar()
    assert len(v) == 1, "retoma de onde parou, sem gastar de novo"
    outra.placa.pecas["R1"].valor = "10k"
    assert outra.claude()["velha"] and not outra.claude()["pronta"]


def test_mover_peca_reavalia_so_o_que_mudou(pronta, monkeypatch):
    v = _claude(monkeypatch)
    i = next(i for i in pronta.itens if i.veredito == "Aceito" and i.regra == "desacoplamento")
    del pronta.dados["claude"]["decisoes"][i.chave]
    pronta.recalcular()
    assert pronta.claude()["avaliando"] == 1
    with pytest.raises(ErroDePdf, match="concluídos"):
        gerar(pronta, "x.pdf")
    pronta.reavaliar()
    assert not pronta.claude()["avaliando"] and len(v) == 1 and len(re.findall(r"^\d+\. ", v[0][0].split("<pontos>")[1], re.M)) == 1


def test_cancelar_e_falha_guardam_o_que_ja_foi_feito(s, monkeypatch):
    from analisador import analise
    from analisador.sessao import Cancelada
    _claude(monkeypatch)
    monkeypatch.setattr(analise, "revisao", lambda *a: s.cancelar())
    with pytest.raises(Cancelada):
        s.analisar()
    assert s.claude()["resumo"] and not s.claude()["pronta"]

    def limite(*a):
        raise ia.ErroIA("limite de uso")
    monkeypatch.setattr(analise, "revisao", limite)
    with pytest.raises(ia.ErroIA, match="limite"):
        s.analisar()


def test_aceite_do_responsavel(s, monkeypatch):
    _claude(monkeypatch, decidir=lambda t: dict(decisao="corrigir", texto="não atende.", acao="mover."))
    s.analisar()
    i = next(i for i in s.itens if i.veredito == CORRIGIR)
    with pytest.raises(ErroDeValor):
        s.salvar([dict(grupo="aceite", alvo=i.id, texto="ok")])
    s.salvar([dict(grupo="aceite", alvo=i.id, texto="validado em bancada com ondulação de 20 mV")])
    j = next(k for k in s.itens if k.titulo == i.titulo and k.regra == i.regra)
    assert j.veredito == "Aceito" and "registrado pelo responsável" in j.justificativa


def test_analise_com_resposta_ruim(s, monkeypatch):
    from analisador import analise
    for ruim in ("não sei", "{}", "[1]"):
        monkeypatch.setattr(analise, "chamar", lambda *a, r=ruim, **k: r)
        with pytest.raises(ia.ErroIA):
            s.analisar()
    _claude(monkeypatch, {"resumo": 5, "consumos": {"a": 1}, "pecas": "x", "premissas": 3}, {"achados": "x", "bons": 1}, lambda t: {"decisao": None})
    s.analisar()
    assert s.claude()["pronta"]


def test_todo_texto_comeca_com_maiuscula(pronta):
    """Nenhum valor, limite ou frase começa com minúscula."""
    ruim = re.compile(r"[a-zà-ú]")
    textos = [getattr(i, c) for i in pronta.itens for c in ("titulo", "valor", "limite", "motivo", "conserto", "etiqueta", "fonte", "justificativa", "ensaio")]
    for n in ("calor", "loop", "impedancia", "queda"):
        m = pronta.mapa(n)
        textos += [m["resumo"], m["nota"], m["comentario"], *(c[k] for c in m["cartoes"] for k in ("titulo", "valor", "texto", "conserto", "justificativa"))]
    for c in pronta.resumo()["correntes"]:
        textos += [x[k] for x in c["linhas"] for k in ("texto", "fonte")]
    for ref in ("U2", "U3", "U5"):
        textos += [x[k] for x in pronta.peca(ref)["campos"] for k in ("rotulo", "etiqueta", "fonte")]
    assert not [t for t in textos if t and ruim.match(t)]


def test_relatorio_formal(s, monkeypatch, tmp_path):
    from pypdf import PdfReader
    _claude(monkeypatch, decidir=lambda t: dict(decisao="corrigir", texto="a distância excede o critério.", acao="aproximar o capacitor.") if "U2 pino 3" in t else _aceita(t))
    with pytest.raises(ErroDePdf):
        gerar(s, str(tmp_path / "antes.pdf"))
    s.analisar()
    s.relatorio_dados("Fulano", "Empresa X", "B", "Projeto Y")
    t = " ".join(" ".join(p.extract_text() for p in PdfReader(gerar(s, str(tmp_path / "a.pdf"))).pages).split())
    for q in ("Requer correção antes da fabricação", "Análise térmica", "Laços de corrente", "Queda de tensão", "Fulano", "Revisão B", "Aproximar o capacitor.", "Temperatura uniforme.", "Página 1 de"):
        assert q in t, q
    for q in ("caixa d'água", "talvez", "não achei", "opinião", "Atenção", "Não avaliado", "Em avaliação", "certeza"):
        assert q.lower() not in t.lower(), q
    s.salvar([dict(grupo="aceite", alvo=next(i.id for i in s.itens if i.veredito == CORRIGIR), texto="validado em bancada com ondulação de 20 mV")])
    t = " ".join(PdfReader(gerar(s, str(tmp_path / "b.pdf"))).pages[0].extract_text().split())
    assert "Conforme para fabricação do protótipo" in t


def test_renovacao_do_limite_em_portugues():
    assert ia._renova("You've hit your weekly limit · resets Dec 30, 1am (America/Sao_Paulo)") == " Renovação em 30/12, às 1h."
    assert ia._renova("5-hour limit reached ∙ resets 12:30pm") == " Renovação às 12h30."
    assert "Mensagem do serviço" in ia._renova("limit")


def test_analise_de_versao_antiga_e_refeita(pronta, monkeypatch):
    v = _claude(monkeypatch)
    del pronta.dados["claude"]["formato"]
    pronta.recalcular()
    assert not pronta.claude()["pronta"]
    pronta.analisar()
    assert pronta.claude()["pronta"] and len(v) == 3, "as três perguntas são refeitas no padrão atual"


def test_modo_de_video(monkeypatch, s):
    from PySide6.QtGui import QColor, QImage
    from analisador import janela
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("QTWEBENGINE_CHROMIUM_FLAGS", "")
    monkeypatch.setenv("QSG_RHI_BACKEND", "")
    marca = os.path.join(s.pasta, janela.MARCA)
    s.opcoes(video="compativel")
    assert s.opcoes()["video"] == "opengl", "o modo retirado vira OpenGL"
    assert janela._preparar_video("direto", s) == "direto" and not os.environ["QSG_RHI_BACKEND"]
    assert janela._preparar_video("opengl", s) == "opengl" and os.environ["QSG_RHI_BACKEND"] == "opengl" and os.path.exists(marca)
    assert "--disable-gpu-compositing" not in os.environ["QTWEBENGINE_CHROMIUM_FLAGS"], "pinta na área de trabalho do Windows"
    # a abertura não foi confirmada: a próxima usa Direct3D e guarda a escolha
    assert janela._preparar_video("opengl", s) == "direto" and s.opcoes()["video"] == "opengl" and not os.path.exists(marca), "uma falha só vale para esta abertura"
    janela._preparar_video("opengl", s)
    assert janela._preparar_video("opengl", s) == "direto" and s.opcoes()["video"] == "direto", "duas seguidas valem para sempre"
    janela._preparar_video("opengl", s)
    janela._confirmar_video(s)
    assert janela._preparar_video("opengl", s) == "opengl"
    im = QImage(1440, 880, QImage.Format.Format_RGB32)
    im.fill(QColor("#101417"))
    assert janela._vazia(im) and janela._vazia(QImage())
    for x in range(200, 700):
        for y in range(100, 200):
            im.setPixel(x, y, 0xFFFFFF if x % 40 < 20 else 0x62E3A1)
    assert not janela._vazia(im)


def test_modelo_escolhido_e_registrado(monkeypatch, s):
    try:
        ajuda = " ".join(ia.TRAVAS) + " --model"
        for m in ("fable", "sonnet", "opus"):
            ia.escolher(m)
            cmd = ia.comando("claude", ajuda)
            assert cmd[cmd.index("--model") + 1] == m
        ia.escolher("--perigo")
        assert ia._escolha["modelo"] == "opus", "só os três nomes entram na linha de comando"
        assert "--model" not in ia.comando("claude", " ".join(ia.TRAVAS))
        assert ia.nome_do_modelo("claude-opus-5-6[1m]") == "Claude Opus 5.6" and ia.nome_do_modelo("claude-haiku-4-5-20251001") == "Claude Haiku 4.5" and ia.nome_do_modelo("claude-sonnet-5") == "Claude Sonnet 5"
        ia.usados()
        ia._anotar({"modelUsage": {"claude-haiku-4-5-20251001": {"outputTokens": 900}, "claude-opus-5-6": {"outputTokens": 10}}})
        assert ia.usados() == ["Claude Opus 5.6"]
    finally:
        ia.escolher("opus")


def test_modelo_no_resultado_e_refazer(s, monkeypatch):
    _claude(monkeypatch)
    monkeypatch.setattr(ia, "usados", lambda: ["Claude Opus 5.6"])
    s.analisar()
    assert s.claude()["modelos"] == ["Claude Opus 5.6"]
    monkeypatch.setattr(ia, "usados", lambda: ["Claude Fable 5.2"])
    s.refazer()
    assert not s.claude()["pronta"]
    s.analisar()
    assert s.claude()["pronta"] and s.claude()["modelos"] == ["Claude Fable 5.2"]


def test_distancia_ate_o_gnd_igual_a_geometria(tmp_path):
    """A consulta em Rust contra a conta direta com o plano inteiro."""
    import numpy as np
    from shapely.geometry import MultiPolygon, Point
    from analisador.geometria import poligonos
    s = Sessao(str(tmp_path / "d"))
    s.abrir(PCB)
    xs, ys = zip(*s.placa.contorno)
    sorte = np.random.default_rng(3)
    for c in s.placa.cobres:
        area = MultiPolygon([q for q in poligonos(s.geo.gnd[c.nome]) if q.area >= 20])
        for x, y in sorte.random((300, 2)) * [max(xs) - min(xs) + 4, max(ys) - min(ys) + 4] + [min(xs) - 2, min(ys) - 2]:
            d, certo = s.geo.chao(c.nome).distancia(x, y, 1.0), area.distance(Point(x, y)) if not area.is_empty else 9
            assert d is None if certo > 1 else d == pytest.approx(certo, abs=1e-9)


def test_leitor_em_rust():
    assert nucleo.arvore('(a (b 1.5 "x y") "ç\\"\\\\" ())') == ["a", ["b", "1.5", "x y"], 'ç"\\', []]
    for ruim in ("(a", "(a))", '(a "b', ""):
        with pytest.raises(ValueError):
            nucleo.arvore(ruim)


@pytest.fixture
def volta_ao_portugues():
    from analisador import idioma
    yield idioma
    idioma.escolher("pt")


def test_todo_texto_tem_traducao_e_as_mesmas_lacunas():
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
    import textos
    for i in ("en", "de"):
        falta, sobra = textos.faltam(i)
        assert not falta and not sobra, (i, falta[:5], sobra[:5])
        with open(os.path.join(textos.RAIZ, "analisador", "idiomas", f"{i}.json"), encoding="utf-8") as f:
            for pt, tr in json.load(f).items():
                assert sorted(re.findall(r"\{\d\}", pt)) == sorted(re.findall(r"\{\d\}", tr)), pt
                assert pt[:1].isspace() == tr[:1].isspace() and pt[-1:].isspace() == tr[-1:].isspace(), pt


def test_trocar_idioma_nao_muda_os_pontos(tmp_path, volta_ao_portugues):
    """Decisões e aceites são guardados pela chave em português: ela não pode mudar com o idioma."""
    from analisador import mapas
    idioma, chaves = volta_ao_portugues, {}
    s = Sessao(str(tmp_path / "d"))
    s.abrir(PCB)
    for i in ("pt", "en", "de"):
        s.mudar_idioma(i)
        assert s.opcoes()["idioma"] == i
        chaves[i] = sorted([x.chave for x in s.itens] + [c["chave"] for n in mapas.NOMES for c in s.mapa(n)["cartoes"]])
        junto = " ".join(str(x) for q in s.itens for x in (q.titulo, q.valor, q.limite, q.motivo, q.conserto, q.fonte, q.etiqueta))
        assert i == "pt" or not re.search(r"[ãõ]|\b(trilha|até|pino|corrente|rede)\b", junto)
        gerado = json.loads(json.dumps(s.resumo()))
        assert gerado["grupos"]["esd"] == {"pt": "Proteção contra ESD", "en": "ESD protection", "de": "ESD-Schutz"}[i]
    assert chaves["pt"] == chaves["en"] == chaves["de"] and not idioma.faltando


def test_traducao_da_analise_e_dos_numeros(s, monkeypatch, volta_ao_portugues, tmp_path):
    from analisador import analise
    _claude(monkeypatch)
    s.analisar()
    antes = {i.chave: i.veredito for i in s.itens}
    s.mudar_idioma("en")
    n = s.claude()["traduzir"]
    assert n and s.claude()["pronta"], "a análise continua valendo"
    pedidos = []

    def traduz(texto, web=False, limite=0, forte=False, grupo=""):
        o = json.loads(texto[texto.index('\n\n{"1"'):])
        pedidos.append(len(o))
        return json.dumps({"t": {k: ("wrong 999 " if k == "2" else "EN ") + v for k, v in o.items()}})
    monkeypatch.setattr(analise, "chamar", traduz)
    s.traduzir()
    assert pedidos == [n] and s.claude()["traduzir"] == 0
    assert s.claude()["resumo"].startswith("EN ")
    assert "999" not in json.dumps(s.dados["claude"]["traducoes"]), "tradução que muda número é recusada"
    assert {i.chave: i.veredito for i in s.itens} == antes
    s.traduzir()
    assert len(pedidos) == 1, "o que já foi traduzido não é pedido de novo"
    pdf = gerar(s, str(tmp_path / "r.pdf"))
    from pypdf import PdfReader
    t = PdfReader(pdf)
    assert t.metadata.title.startswith("Technical report") and "Purpose and scope" in t.pages[1].extract_text()
    s.mudar_idioma("pt")
    assert not s.claude()["resumo"].startswith("EN ") and s.claude()["traduzir"] == 0


def test_numero_e_data_no_idioma(volta_ao_portugues):
    i = volta_ao_portugues
    assert i.numero(3.30) == "3,3" and i.data("28/12/2026") == "28/12/2026"
    i.escolher("en")
    assert i.numero(3.30) == "3.3" and i.pt(i.numero(3.30)) == "3,3" and i.data("28/12/2026") == "2026-12-28"
    aviso = i.T("Até {0} mm", i.numero(2.5))
    i.escolher("de")
    assert i.numero(3.30) == "3,3" and i.data("28/12/2026") == "28.12.2026" and i.de_novo(aviso) == "Bis 2,5 mm"


def test_escala_fica_guardada_e_tem_limite(tmp_path):
    s = Sessao(str(tmp_path / "d"))
    assert s.opcoes()["escala"] == 1.0 and s.opcoes(escala=1.5) and s.opcoes()["escala"] == 1.5
    s.opcoes(escala=9.0)
    assert s.opcoes()["escala"] == 2.0


def test_melhoria_nao_e_correcao(s, monkeypatch, tmp_path):
    """Brilho de LED não pode reprovar a placa: vai para seção própria e o parecer continua conforme."""
    def julga(t):
        if "LED branco" in t:
            return dict(decisao="Recomendação", texto="O LED acende em toda a faixa, com brilho variável, e não ultrapassa limite algum.", acao="Ajustar R4 após avaliar o brilho.")
        return _aceita(t)
    v = _claude(monkeypatch, revisao=dict(achados=[dict(titulo="LED branco com pouca margem", certeza="alta", texto="t", conserto="c", pecas=["D2", "R4"], redes=["+3.3V"])], bons=[]), decidir=julga)
    s.analisar()
    i = next(i for i in s.itens if i.regra == "claude")
    assert i.veredito == "Recomendação" and i.conserto.startswith("Ajustar R4") and s.claude()["corrigir"] == sum(x.veredito == CORRIGIR for x in s.itens)
    from pypdf import PdfReader
    t = "\n".join(p.extract_text() for p in PdfReader(gerar(s, str(tmp_path / "r.pdf"))).pages)
    assert "Melhorias para a próxima revisão" in t and "Ajustar R4" in t
    # as três perguntas levam a mesma faixa de LED que os mapas usam
    from analisador.pecas import queda_led
    q = [x for x, _ in v]
    assert len(q) >= 3 and all("D2 com R4 em +3.3V: queda direta de 2,7 a 3,2 V, corrente de 1,5 a 8,8 mA" in x for x in q) and queda_led("LED_BRANCO") == 2.7


def test_analise_da_versao_anterior_so_refaz_a_conclusao(s, monkeypatch):
    v = _claude(monkeypatch)
    s.analisar()
    s.dados["claude"]["formato"] = 2
    assert not s.claude()["pronta"]
    v.clear()
    s.analisar()
    assert len(v) == 1 and "engenheiro responsavel" in v[0][0] and s.claude()["pronta"]


# ---------- defeitos achados rodando placas públicas ----------
def _kicad(tmp_path, texto, nome="p.kicad_pcb"):
    from analisador.kicad_pcb import ler_kicad
    f = tmp_path / nome
    f.write_text(texto, encoding="utf-8")
    return ler_kicad(str(f))


def _peca(ref, valor, pads, enc="L:X", pos="(at 0 0)"):
    ps = "".join(f'(pad "{n}" smd rect (at {i * 2} 0) (size 1 1) (layers "F.Cu") (net {r[0]} "{r[1]}"))' for i, (n, r) in enumerate(pads))
    return f'(footprint "{enc}" (layer "F.Cu") {pos} (property "Reference" "{ref}" (at 0 0)) (property "Value" "{valor}" (at 0 0)) {ps})'


_CAB = '(kicad_pcb (version {v}) (general (thickness 1.6)) (layers (0 "F.Cu" signal) (31 "B.Cu" signal) (44 "Edge.Cuts" user))'


def test_barra_de_led_em_serie(tmp_path):
    """24 V com 7 LEDs e um resistor de 100 ohms no meio: a queda é a dos sete, não a de um."""
    from analisador import mapas
    from analisador.checagens import Contexto
    from analisador.geometria import Geo
    n = lambda k: (k + 10, f"N{k}")
    ps = [_peca("D1", "LED", [("1", (1, "+24V")), ("2", n(1))], pos="(at 5 0)"), _peca("R1", "100R", [("1", n(1)), ("2", n(2))], pos="(at 10 0)")]
    ps += [_peca(f"D{k}", "LED", [("1", n(k)), ("2", n(k + 1) if k < 7 else (2, "GND"))], pos=f"(at {5 * k + 5} 0)") for k in range(2, 8)]
    p = _kicad(tmp_path, _CAB.format(v=20221018) + "".join(ps) + ")")
    c = Contexto(p, Geo(p), {})
    linhas, faltam = c.consumos("+24V")
    assert len(linhas) == 1 and not faltam and abs(linhas[0]["a"] - (24 - 7 * 1.8) / 100) < 1e-9 and len(linhas[0]["leds"]) == 7
    w = mapas.potencias(c)[0]
    assert abs(sum(x[0] for x in w.values()) - 24 * linhas[0]["a"]) < 1e-6, "a potência das peças soma a da fonte"
    from analisador.analise import leds
    assert "em serie com R1" in leds(p, c)[0]


def test_peca_do_kicad_11(tmp_path):
    a = _kicad(tmp_path, _CAB.format(v=20260206) + _peca("R1", "1k", [("1", (1, "A")), ("2", (2, "B"))], pos="(at 40 30 90)") + ")", "a.kicad_pcb")
    b = _kicad(tmp_path, _CAB.format(v=20261031) + _peca("R1", "1k", [("1", (1, "A")), ("2", (2, "B"))], pos="(transform (translate 40 30) (rotate 90) (scale 1 1))") + ")", "b.kicad_pcb")
    assert [(q.x, q.y) for q in a.pads] == [(q.x, q.y) for q in b.pads] and abs(a.pads[0].x - 40) < 1e-6 and not [x for x in b.avisos if "escala" in x]


def test_camadas_com_nome_da_pessoa(tmp_path):
    p = _kicad(tmp_path, '(kicad_pcb (version 4) (general (thickness 1.6)) (layers (0 Dessus signal) (1 Meio power) (31 Dessous signal) (44 Edge.Cuts user))'
               '(net 0 "") (net 1 GND) (segment (start 0 0) (end 9 0) (width 0.3) (layer Dessous) (net 1)) (via (at 9 0) (size 0.8) (drill 0.4) (layers Dessus Dessous) (net 1)))')
    assert [c.nome for c in p.cobres] == ["F.Cu", "In1.Cu", "B.Cu"] and p.trilhas[0].camada == "B.Cu" and len(p.pads) == 3


def test_borda_da_malha_antiga(tmp_path):
    z = '(net 0 "") (net 1 "GND") (segment (start 1 1) (end 9 1) (width 0.3) (layer "F.Cu") (net 1)) (zone (net 1) (net_name "GND") (layer "F.Cu") (min_thickness 0.2) {t} (fill yes) (filled_polygon (layer "F.Cu") (pts (xy 0 0) (xy 10 0) (xy 10 10) (xy 0 10)))))'
    from analisador.geometria import Geo
    area = lambda v, t: Geo(_kicad(tmp_path, _CAB.format(v=v) + z.format(t=t))).cobre["F.Cu", "GND"].area
    assert 103.9 < area(20171130, "") < 104.05 and abs(area(20171130, "(filled_areas_thickness no)") - 100) < 0.01 and abs(area(20260206, "") - 100) < 0.01


def test_no_de_comutacao_e_ponto_de_teste(tmp_path):
    from analisador.pecas import Catalogo
    ps = [_peca("L1", "4.7uH", [("1", (1, "+5V")), ("2", (3, "N$1"))]), _peca("U1", "XYZ123", [("1", (3, "N$1")), ("2", (2, "GND")), ("3", (4, "SDA"))]),
          _peca("FB1", "BLM18", [("1", (1, "+5V")), ("2", (5, "N$2"))]), _peca("U2", "ABC", [("1", (5, "N$2")), ("2", (2, "GND"))]), _peca("P9", "TESTE", [("1", (4, "SDA"))]), _peca("J1", "BAT", [("1", (1, "+5V"))])]
    c = Catalogo(_kicad(tmp_path, _CAB.format(v=20221018) + "".join(ps) + ")"))
    assert "N$1" not in c.alimentacao and "N$2" in c.alimentacao and c.tipo["P9"] == "teste" and c.tipo["J1"] == "conector"


def test_placa_sem_gnd_nao_quebra(tmp_path):
    p = _CAB.format(v=20221018) + "(net 0 \"\") (net 1 \"SPI_CLK\")" + _peca("U1", "A", [("1", (1, "SPI_CLK"))]) + _peca("U2", "B", [("1", (1, "SPI_CLK"))], pos="(at 20 0)") + '(segment (start 0 0) (end 20 0) (width 0.2) (layer "F.Cu") (net 1)))'
    (tmp_path / "s.kicad_pcb").write_text(p)
    s = Sessao(str(tmp_path / "d"))
    s.abrir(str(tmp_path / "s.kicad_pcb"))
    assert s.mapa("loop") and s.mapa("impedancia")


def test_sinal_com_tensao_no_nome_e_conector_x():
    from analisador.pecas import _alimenta
    assert not any(map(_alimenta, ("/SoM_IO/I2C0_SCL_1V8", "Data_In_5V", "/VPP/MCLR", "/PowerInput/5V_Feedback", "/Display/TMDS_SCL_5V0")))
    from analisador.pecas import _NO_INTERNO
    assert _NO_INTERNO.search("/USB/VBUS_DET") and not _NO_INTERNO.search("/PowerInput/VIN_FUSED")
    assert all(map(_alimenta, ("+3.3V", "/ESP32/3V3", "/3V3", "VDD_SPI", "/BM1370/1V2", "VBUS", "Board_6-+3V3", "/Power/VDD")))


# ---------- esquema ao lado da placa ----------
KICAD = os.path.join(AQUI, "Sniffer-CAN.kicad_pcb")
ESQ = os.path.join(AQUI, "Sniffer-CAN.kicad_sch")


def _sch(corpo, uid="raiz", libs=""):
    return f'(kicad_sch (version 20230121) (generator eeschema) (uuid "{uid}") (paper "A4") (lib_symbols {_LIB} {libs}) {corpo})'


_PINO = lambda n, x, a, t="passive", nome="~": f'(pin {t} line (at {x} 0 {a}) (length 2.54) (name "{nome}" (effects (font (size 1.27 1.27)))) (number "{n}" (effects (font (size 1.27 1.27)))))'
_LIB = f"""(symbol "R" (symbol "R_1_1" (rectangle (start -2.54 1) (end 2.54 -1) (stroke (width 0) (type default)) (fill (type none))) {_PINO(1, -5.08, 0)} {_PINO(2, 5.08, 180)}))
 (symbol "GND" (power) (symbol "GND_1_1" {_PINO(1, 0, 0, "power_in", "GND")})) (symbol "FLAG" (power) (symbol "FLAG_1_1" {_PINO(1, 0, 0, "power_out")}))"""


def _inst(lib, ref, x, y, ang=0, extra="", caminho="/raiz", valor=""):
    return f'(symbol (lib_id "{lib}") (at {x} {y} {ang}) {extra} (unit 1) (on_board yes) (uuid "{ref}") (property "Reference" "{ref}" (at {x} {y} 0) (effects (font (size 1.27 1.27)))) (property "Value" "{valor or lib}" (at {x} {y} 0) (effects (font (size 1.27 1.27)))) (instances (project "p" (path "{caminho}" (reference "{ref}") (unit 1)))))'


_fio = lambda *p: f"(wire (pts (xy {p[0]} {p[1]}) (xy {p[2]} {p[3]})) (stroke (width 0) (type default)))"


def _grupos(arq):
    from analisador.esquema import ler_esquema
    e = ler_esquema(str(arq))
    g = {}
    for f in e.folhas:
        for p in f.pecas:
            for x, y, num, no, *_ in p["pinos"]:
                if p["ref"]:
                    g.setdefault(e.u.raiz(no), set()).update(f"{p['ref']}.{n}" for n in num)
    return sorted(sorted(v) for v in g.values())


def test_esquema_cruza_com_a_placa():
    from analisador.esquema import achar, ler_esquema
    p = ler_kicad(KICAD)
    assert achar(KICAD) == ESQ
    m = ler_esquema(ESQ).montar(p)
    assert m["diferencas"] == dict(so_esquema=[], so_placa=[], pinos=[]) and m["comuns"] == 41 and not m["estranho"]
    f = m["folhas"][0]
    assert all(r["n"] for r in f["redes"] if any(q[0] == "l" for q in r["p"]))          # nenhum fio ficou sem a rede da placa
    u2 = next(q for q in f["pecas"] if q["r"] == "U2")
    assert {n[2]: n[3] for n in u2["n"]} == {k: v for k, v in p.pecas["U2"].pinos.items()}


def test_esquema_so_leitura(tmp_path):
    import shutil
    for a in (KICAD, ESQ):
        shutil.copy(a, tmp_path)
    antes = {q.name: hashlib.sha256(q.read_bytes()).hexdigest() for q in tmp_path.iterdir()}
    s = Sessao(str(tmp_path / "dados"))
    s.abrir(str(tmp_path / "Sniffer-CAN.kicad_pcb"))
    assert s.esquema()["comuns"] == 41
    assert antes == {q.name: hashlib.sha256(q.read_bytes()).hexdigest() for q in tmp_path.iterdir() if q.is_file()}


def test_esquema_ligacoes(tmp_path):
    """Fio que cruza sem ponto não liga; com ponto liga; PWR_FLAG não dá nome; energia de mesmo nome liga de longe."""
    f = tmp_path / "a.kicad_sch"
    base = _inst("R", "R1", 100, 100) + _inst("R", "R2", 100, 120) + _fio(105.08, 100, 120, 100) + _fio(110, 90, 110, 130) + _fio(105.08, 120, 110, 120)
    f.write_text(_sch(base + "(junction (at 110 120) (diameter 0))"), encoding="utf-8")
    assert ["R1.2"] in _grupos(f) and ["R2.2"] in _grupos(f)
    f.write_text(_sch(base + "(junction (at 110 120) (diameter 0)) (junction (at 110 100) (diameter 0))"), encoding="utf-8")
    assert ["R1.2", "R2.2"] in _grupos(f)
    f.write_text(_sch(_inst("R", "R1", 100, 100) + _inst("R", "R2", 100, 120) + _inst("GND", "#PWR1", 94.92, 100) + _inst("GND", "#PWR2", 94.92, 120) + _inst("FLAG", "#FLG1", 105.08, 100) + _inst("FLAG", "#FLG2", 105.08, 120)), encoding="utf-8")
    assert _grupos(f) == [["R1.1", "R2.1"], ["R1.2"], ["R2.2"]]


def test_esquema_giro_e_espelho(tmp_path):
    from analisador.esquema import ler_esquema
    f = tmp_path / "a.kicad_sch"
    for ang, esp, onde in ((0, "", (94.92, 100)), (90, "", (100, 105.08)), (180, "", (105.08, 100)), (270, "", (100, 94.92)), (0, "(mirror y)", (105.08, 100)), (90, "(mirror x)", (100, 94.92)), (90, "(mirror y)", (100, 105.08))):
        f.write_text(_sch(_inst("R", "R1", 100, 100, ang, esp)), encoding="utf-8")
        assert ler_esquema(str(f)).folhas[0].pecas[0]["pinos"][0][:2] == pytest.approx(onde), (ang, esp)


def test_esquema_folha_repetida(tmp_path):
    """A mesma folha usada duas vezes: cada uso tem os componentes dele, e a etiqueta hierárquica não mistura os dois."""
    et = '(hierarchical_label "SAI" (shape output) (at 105.08 100 0) (effects (font (size 1.27 1.27)) (justify left)))'
    um = _inst("R", "R1", 100, 100).replace('(path "/raiz" (reference "R1") (unit 1))', '(path "/raiz/a" (reference "R1") (unit 1)) (path "/raiz/b" (reference "R2") (unit 1))')
    (tmp_path / "canal.kicad_sch").write_text(_sch(um + et, "filha"), encoding="utf-8")
    folha = lambda u, y: f'(sheet (at 50 {y}) (size 20 10) (uuid "{u}") (property "Sheetname" "{u}" (at 50 {y} 0)) (property "Sheetfile" "canal.kicad_sch" (at 50 {y} 0)) (pin "SAI" output (at 70 {y + 5} 0) (effects (font (size 1.27 1.27)))))'
    f = tmp_path / "raiz.kicad_sch"
    f.write_text(_sch(folha("a", 50) + folha("b", 80) + _inst("R", "R3", 75.08, 55) + _inst("R", "R4", 75.08, 85)), encoding="utf-8")
    assert _grupos(f) == [["R1.1"], ["R1.2", "R3.1"], ["R2.1"], ["R2.2", "R4.1"], ["R3.2"], ["R4.2"]]


def test_esquema_que_chama_a_si_mesmo(tmp_path):
    from analisador.esquema import ler_esquema
    f = tmp_path / "a.kicad_sch"
    f.write_text(_sch('(sheet (at 50 50) (size 20 10) (uuid "x") (property "Sheetname" "x" (at 0 0 0)) (property "Sheetfile" "a.kicad_sch" (at 0 0 0)))'), encoding="utf-8")
    assert len(ler_esquema(str(f)).folhas) == 1


def test_esquema_com_defeito_ou_de_outro_projeto(tmp_path, s):
    from analisador.esquema import ler_esquema
    for nome, t in (("a.kicad_sch", "(kicad_sch (version 1)"), ("b.sch", "EESchema Schematic File Version 4"), ("c.sch", "nada"), ("d.kicad_sch", "(kicad_pcb)"), ("e.SchDoc", "|RECORD=31"), ("f.sch", '<eagle><drawing></drawing></eagle>')):
        (tmp_path / nome).write_text(t, encoding="utf-8")
        with pytest.raises(ErroDeLeitura):
            ler_esquema(str(tmp_path / nome))
    f = tmp_path / "outro.kicad_sch"
    f.write_text(_sch(_inst("R", "R1", 100, 100) + _inst("R", "R900", 100, 120) + _inst("R", "R901", 100, 140)), encoding="utf-8")
    with pytest.raises(ErroDeLeitura, match="não corresponde"):
        s.esquema(str(f))
    assert s.esquema(ESQ)["comuns"] == 41 and Sessao(s.pasta).abrir(PLACA) is None        # a placa em IPC-2581 aceita o esquema do KiCad
    t = Sessao(s.pasta)
    t.abrir(PLACA)
    assert t.esquema()["comuns"] == 41                                                    # e lembra qual é


def test_esquema_dentro_do_zip(tmp_path):
    import zipfile
    z = tmp_path / "p.zip"
    with zipfile.ZipFile(z, "w") as a:
        a.write(KICAD, "proj/Sniffer-CAN.kicad_pcb")
        a.write(ESQ, "proj/Sniffer-CAN.kicad_sch")
        a.writestr("../fora.kicad_sch", "x")
    s = Sessao(str(tmp_path / "d"))
    s.abrir(str(z))
    assert s.esquema()["comuns"] == 41 and not (tmp_path / "fora.kicad_sch").exists() and s.placa.caminho == str(z)


def test_esquema_do_eagle(tmp_path):
    from analisador.esquema import ler_esquema
    f = tmp_path / "a.sch"
    f.write_text("""<?xml version="1.0"?><eagle version="9.6.2"><drawing><schematic><libraries><library name="l"><symbols><symbol name="R"><wire x1="-2" y1="0" x2="2" y2="0" width="0.2" layer="94"/><text x="0" y="2" size="1.7" layer="95">&gt;NAME</text>
<pin name="A" x="-5" y="0" length="short"/><pin name="B" x="5" y="0" length="short" rot="R180"/></symbol></symbols><devicesets><deviceset name="R"><gates><gate name="G$1" symbol="R" x="0" y="0"/></gates><devices><device name="" package="0603"><connects><connect gate="G$1" pin="A" pad="1"/><connect gate="G$1" pin="B" pad="2 3"/></connects></device></devices></deviceset></devicesets></library></libraries>
<parts><part name="R1" library="l" deviceset="R" device="" value="10k"/></parts><sheets><sheet><plain/><instances><instance part="R1" gate="G$1" x="10" y="10" rot="R90"/></instances><busses/><nets><net name="!RST" class="0"><segment><pinref part="R1" gate="G$1" pin="B"/><wire x1="10" y1="15" x2="10" y2="20" width="0.15" layer="91"/><label x="10" y="20" size="1.7" layer="95"/></segment></net></nets></sheet></sheets></schematic></drawing></eagle>""", encoding="utf-8")
    e = ler_esquema(str(f))
    p = e.folhas[0].pecas[0]
    assert p["ref"] == "R1" and p["valor"] == "10k" and p["pinos"][1][2] == ["2", "3"]
    assert p["pinos"][1][:2] == pytest.approx((10, -15)) and p["pinos"][1][3] == ("rede", "!RST") and p["pinos"][0][3] is None
    assert any(q[-2] == "~{RST}" for _, g in e.folhas[0].fios for q in g if q[0] == "t")
