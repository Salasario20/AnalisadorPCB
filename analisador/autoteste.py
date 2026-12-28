"""Confere se a instalação está inteira: python main.py --autoteste"""
from __future__ import annotations

import os
import tempfile
import traceback

# Placa mínima em polegadas, só com cobre em cima e sem GND embaixo.
MINI = """<?xml version="1.0"?><IPC-2581 revision="C" xmlns="http://webstds.ipc.org/2581">
<Content><DictionaryStandard units="INCH"><EntryStandard id="A"><RectCenter width="0.05" height="0.05"/></EntryStandard></DictionaryStandard></Content>
<Bom name="b"><BomItem OEMDesignNumberRef="x"><RefDes name="U1"/><Characteristics><Textual textualCharacteristicName="Value" textualCharacteristicValue="MISTERIO"/></Characteristics></BomItem></Bom>
<Ecad name="e"><CadHeader units="INCH"/><CadData><Layer name="F.Cu" layerFunction="CONDUCTOR" side="TOP"/>
<Step name="mini"><Profile><Polygon><PolyBegin x="0" y="0"/><PolyStepSegment x="1" y="0"/><PolyStepSegment x="1" y="1"/><PolyStepSegment x="0" y="1"/></Polygon></Profile>
<Component refDes="U1" packageRef="P_1" layerRef="F.Cu"><Location x="0.2" y="0.5"/></Component><Component refDes="J1" packageRef="Terminal_1" layerRef="F.Cu"><Location x="0.8" y="0.5"/></Component>
<LayerFeature layerRef="F.Cu"><Set net="SINAL"><Features><Line startX="0.2" startY="0.5" endX="0.8" endY="0.5"><LineDesc lineWidth="0.01"/></Line></Features>
<Pad><Location x="0.2" y="0.5"/><StandardPrimitiveRef id="A"/><PinRef componentRef="U1" pin="1"/></Pad><Pad><Location x="0.8" y="0.5"/><StandardPrimitiveRef id="A"/><PinRef componentRef="J1" pin="1"/></Pad></Set>
<Set net="+5V"><Features><Line startX="0.2" startY="0.6" endX="0.8" endY="0.6"><LineDesc lineWidth="0.01"/></Line></Features>
<Pad><Location x="0.2" y="0.6"/><StandardPrimitiveRef id="A"/><PinRef componentRef="U1" pin="2"/></Pad><Pad><Location x="0.8" y="0.6"/><StandardPrimitiveRef id="A"/><PinRef componentRef="J1" pin="2"/></Pad></Set></LayerFeature></Step></CadData></Ecad></IPC-2581>"""


def rodar():
    falhas = 0

    def passo(nome, f):
        nonlocal falhas
        try:
            f()
            print(f"[ok]    {nome}")
        except Exception:
            falhas += 1
            print(f"[FALHA] {nome}")
            traceback.print_exc()

    with tempfile.TemporaryDirectory() as d:
        xml = os.path.join(d, "mini.xml")
        with open(xml, "w", encoding="utf-8") as f:
            f.write(MINI)
        from .sessao import Sessao
        s = Sessao(os.path.join(d, "dados"))

        def abrir():
            s.abrir(xml)
            assert abs(s.resumo()["largura"] - 25.4) < 0.01 and s.itens

        def calculo():
            from .nucleo import arvore, cobertura, resolver
            from shapely.geometry import box
            assert abs(resolver(2, [0], [1], [2.0], [1e9, 0.0], [0.0, 1.0])[1] - 0.5) < 1e-6
            assert abs(cobertura(box(0.5, 0.5, 2, 2), 0, 0, 1, 3, 3).sum() - 2.25) < 1e-9 and arvore('(a "b c")') == ["a", "b c"]

        def cena():
            from .cena import montar
            assert len(montar(s.placa, s.geo)["pecas"]) == 2

        def pdf():
            # conclui os pontos sem o Claude, só para conferir se o PDF sai
            from .analise import FORMATO, assinatura
            s.dados["claude"] = dict(resumo="Teste.", formato=FORMATO, placa=assinatura(s.placa), decisoes={})
            s.recalcular()
            s.dados["claude"]["decisoes"] = {p["chave"]: dict(d="ensaio", texto="", acao="Medir.") for p in s._pontos()}
            s.recalcular()
            from .relatorio import gerar
            assert os.path.getsize(gerar(s, os.path.join(d, "r.pdf"))) > 5000

        def tela():
            web = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
            for a in ("index.html", "app.js", "estilo.css", "fontes/Inter-500.ttf"):
                assert os.path.getsize(os.path.join(web, a)) > 500
            from PySide6 import QtWebChannel, QtWebEngineWidgets  # noqa: F401

        def formatos():
            import olefile  # noqa: F401 - leitor do Altium
            from .abrir import abrir_placa
            from .ipc2581 import ErroDeLeitura
            falso = os.path.join(d, "x.PcbDoc")
            with open(falso, "wb") as f:
                f.write(b"nada")
            try:
                abrir_placa(falso, d)
            except ErroDeLeitura:
                return
            raise AssertionError("abriu um arquivo falso")

        for nome, f in (("biblioteca de cálculo em Rust", calculo), ("ler a placa", abrir), ("leitores de Altium, Eagle e ODB++", formatos), ("montar o 3D", cena), ("gerar o PDF", pdf), ("arquivos da tela e Qt", tela)):
            passo(nome, f)
    print("TUDO CERTO" if not falhas else f"{falhas} FALHA(S)")
    return 1 if falhas else 0
