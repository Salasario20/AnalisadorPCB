"""Tira os prints da documentação: abre o programa de verdade, com a placa de exemplo, e fotografa cada tela.

    python tools/prints.py                     # docs/img/*.jpg e docs/img/pdf-*.jpg
    python tools/prints.py --esquema           # só os do esquema ao lado da placa
    python tools/prints.py --galeria PASTA     # docs/img/galeria/*.jpg, de placas baixadas à parte

As respostas do Claude vêm de tools/exemplo/respostas.json. O resto (3D, medidas, mapas e PDF) é o programa calculando.
"""
import os
import sys
import tempfile
import time

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [RAIZ, os.path.join(RAIZ, "tools", "exemplo")]

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import claude_de_exemplo  # noqa: E402
from analisador.janela import Janela  # noqa: E402

PLACA = os.path.abspath(os.path.join(RAIZ, "testes", "Sniffer-CAN.kicad_pcb")).replace("\\", "/")
IMG = os.path.join(RAIZ, "docs", "img")
PRONTO = "!!(analisador.R&&analisador.R.claude.pronta&&analisador.R.claude.traduzir===0&&document.querySelector('#espera').hidden&&document.querySelector('#analise').hidden)"
estado = {"conta": "ausente"}
app = QApplication([sys.argv[0], "--no-sandbox"])
j = None


def esp(s):
    q = QEventLoop()
    QTimer.singleShot(int(s * 1000), q.quit)
    q.exec()


def js(c):
    q, r = QEventLoop(), []
    j.pagina.runJavaScript(c, 0, lambda v: (r.append(v), q.quit()))
    QTimer.singleShot(90000, q.quit)
    q.exec()
    return r[0] if r else None


def ate(c, t=90):
    fim = time.time() + t
    while time.time() < fim:
        if js(c):
            return
        esp(.3)
    raise SystemExit(f"não chegou: {c}")


def foto(nome, corte=None):
    js("document.querySelector('#recado').hidden=true")
    esp(.4)
    im = j.vista.grab().toImage()
    if corte:
        x, y, w, h = map(float, js(f"(()=>{{const r=document.querySelector('{corte}').getBoundingClientRect();return `${{r.x}} ${{r.y}} ${{r.width}} ${{r.height}}`}})()").split())
        im = im.copy(int(x), int(y), int(w), int(h))
    arq = os.path.join(IMG, nome + ".jpg")
    os.makedirs(os.path.dirname(arq), exist_ok=True)
    im.save(arq, "JPG", 87)
    print(nome, flush=True)


def janela(demora=0.0, largura=1440, altura=880, esquema=False):
    global j
    claude_de_exemplo.ligar(demora, lambda: estado["conta"])
    from analisador.sessao import Sessao
    pasta = tempfile.mkdtemp()
    Sessao(pasta).opcoes(idioma="pt", responsavel="Nome do responsável", empresa="Nome da empresa", esquema=esquema)
    j = Janela(pasta=pasta)
    j.resize(largura, altura)
    j.show()


def item(situacao, n=0):
    js(f"analisador.abrirItem(analisador.R.itens.filter(i=>i.veredito=='{situacao}')[{n}].id)")
    esp(2.5)


def principal():
    janela(7.0)
    ate("window.analisador&&!document.querySelector('#entrada').hidden")
    esp(1)
    foto("01-entrada-instalar")
    estado["conta"] = "deslogado"
    js("[...document.querySelectorAll('#entrada-ia button')].find(b=>/erificar/.test(b.textContent))?.click()")
    esp(2)
    foto("02-entrada-login")
    estado["conta"] = "pronto"
    js("[...document.querySelectorAll('#entrada-ia button')].find(b=>/erificar/.test(b.textContent))?.click()")
    esp(9)
    if js("!document.querySelector('#entrada').hidden"):
        foto("03-entrada-conectado")
        js("[...document.querySelectorAll('#entrada-ia button')].find(b=>/^Testar/.test(b.textContent))?.click()")
    ate("!document.querySelector('#inicio').hidden")
    esp(1)
    foto("04-inicio")
    js(f"analisador.abrir('{PLACA}')")
    ate("!document.querySelector('#analise').hidden")
    esp(4)
    foto("05-analise-comeco")
    esp(8)
    foto("06-analise-meio")
    ate(PRONTO)
    esp(7)
    foto("07-resultado")
    for s, a in (("Corrigir", "08-item-corrigir"), ("Recomendação", "09-item-recomendacao"), ("Ensaio", "10-item-ensaio"), ("Aceito", "11-item-aceito")):
        item(s)
        foto(a)
    for regra, a in (("retorno", "12-regra-retorno"), ("esd", "13-regra-esd"), ("largura", "14-regra-corrente"), ("regulador", "15-regra-regulador"), ("cristal", "16-regra-cristal"), ("can", "17-regra-can"), ("desacoplamento", "18-regra-desacoplamento")):
        js(f"analisador.abrirItem(analisador.R.itens.find(i=>i.regra=='{regra}'&&i.linha.length>1||i.regra=='{regra}'&&!['retorno','esd','largura','cristal','desacoplamento'].includes(i.regra)).id)")
        esp(2.5)
        foto(a)
    item("Corrigir")
    js("[...document.querySelectorAll('#cartao button')].find(b=>/^Aceitar/.test(b.textContent)).click();document.querySelector('#janela textarea').value='Distância mantida nesta revisão: o protótipo será medido com osciloscópio no pino 3 do U2.'")
    esp(1)
    foto("19-aceitar")
    js("analisador.fechar();analisador.abrirPeca('U3')")
    esp(2.5)
    foto("20-componente")
    js("analisador.abrirRede('+5V')")
    esp(2.5)
    foto("21-rede-consumo")
    js("analisador.fecharCartao()")
    for m, a in (("calor", "22-mapa-calor"), ("loop", "24-mapa-lacos"), ("impedancia", "26-mapa-impedancia"), ("queda", "28-mapa-queda")):
        js("analisador.abrirMapa('');document.querySelector('[data-v=\"3d\"]').click()")
        esp(2)
        js(f"analisador.abrirMapa('{m}')")
        ate("!!document.querySelector('#mapa .item')")
        esp(4)
        foto(a)
        js("document.querySelector('#mapa .item').click()")
        esp(3)
        foto(f"{int(a[:2]) + 1}-{a[3:]}-detalhe")
    js("analisador.abrirMapa('')")
    esp(1)
    js("document.querySelector('[data-v=cima]').click()")
    esp(2.5)
    foto("30-vista-cima", "#palco")
    js("document.querySelector('[data-v=baixo]').click()")
    esp(2.5)
    foto("31-vista-baixo", "#palco")
    js("document.querySelector('[data-v=\"3d\"]').click();for(const k of ['pecas','marcas'])document.querySelector('#v-'+k).click()")
    esp(2.5)
    foto("32-sem-componentes", "#palco")
    js("for(const k of ['pecas','marcas'])document.querySelector('#v-'+k).click();const c=document.querySelector('#c-cor');c.value='preta';c.dispatchEvent(new Event('change',{bubbles:true}))")
    esp(3)
    foto("33-cor-preta", "#palco")
    js("const c2=document.querySelector('#c-cor');c2.value='azul';c2.dispatchEvent(new Event('change',{bubbles:true}));analisador.mostrarAba('ia')")
    esp(1)
    p = claude_de_exemplo.DADOS["conversa"]["pergunta"]
    js(f"document.querySelector('#ia-texto').value={p!r};document.querySelector('#ia-form').requestSubmit()")
    esp(10)
    foto("34-perguntar")
    js("analisador.mostrarAba('res');analisador.configurar()")
    esp(1)
    foto("35-configuracoes")
    js("analisador.fechar();analisador.pdf()")
    esp(1.5)
    foto("36-emitir")
    js("analisador.fechar();analisador.escala(1.4)")
    esp(3)
    foto("37-escala-140")
    js("analisador.escala(1)")
    for k, i in ((38, "en"), (39, "de")):
        js(f"analisador.mudarIdioma('{i}')")
        esp(1)
        ate(PRONTO)
        esp(3)
        foto(f"{k}-idioma-{i}")
    js("analisador.mudarIdioma('pt')")
    esp(2)
    ate(PRONTO)
    documento()
    j.close()


def esquema():
    estado["conta"] = "pronto"
    janela(0.0, esquema=True)
    ate("window.analisador&&!document.querySelector('#inicio').hidden")
    js(f"analisador.abrir('{PLACA}')")
    esp(2)
    ate(PRONTO)
    esp(8)
    foto("40-esquema")
    item("Corrigir")
    foto("41-esquema-item")
    js("analisador.abrirPeca('U3')")
    esp(2.5)
    foto("42-esquema-componente")
    js("analisador.esq.ajustar();analisador.abrirRede('/CAN_TX')")
    esp(2.5)
    foto("43-esquema-rede")
    js("analisador.abrirMapa('calor')")
    ate("!!document.querySelector('#mapa .item')")
    esp(3)
    js("document.querySelector('#mapa .item').click()")
    esp(3)
    foto("44-esquema-mapa")
    js("analisador.abrirMapa('')")
    for i in ("pt", "en", "de"):
        js(f"analisador.mudarIdioma('{i}')")
        esp(1)
        ate(PRONTO)
        item("Corrigir")
        foto(f"../figuras/{i}-esquema")
    j.close()


def documento():
    """O PDF com as figuras tiradas pela tela, página por página."""
    destino = os.path.join(tempfile.mkdtemp(), "relatorio.pdf").replace("\\", "/")
    from PySide6.QtWidgets import QFileDialog
    QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (destino, ""))
    from PySide6.QtGui import QDesktopServices
    QDesktopServices.openUrl = staticmethod(lambda u: True)
    js("analisador.pdf()")
    esp(1.5)
    js("[...document.querySelectorAll('#janela button')].find(b=>/^Emitir/.test(b.textContent)).click()")
    fim = time.time() + 120
    while time.time() < fim and not os.path.exists(destino):
        esp(1)
    esp(2)
    import shutil
    import subprocess
    shutil.copy(destino, os.path.join(RAIZ, "docs", "Exemplo de relatorio tecnico.pdf"))
    subprocess.run(["pdftoppm", "-r", "75", "-jpeg", "-jpegopt", "quality=85", destino, os.path.join(IMG, "pdf")], check=True)
    print("pdf", flush=True)


def galeria(pasta):
    estado["conta"] = "pronto"
    janela(0.0)
    ate("window.analisador&&!document.querySelector('#inicio').hidden")
    for a in sorted(os.listdir(pasta)):
        js(f"analisador.abrir({os.path.abspath(os.path.join(pasta, a))!r})")
        esp(3)
        try:
            ate(PRONTO, 240)
        except SystemExit as e:
            print(a, e)
            continue
        esp(12)
        n = os.path.splitext(a)[0]
        js("for(const k of ['marcas','nomes'])if(document.querySelector('#v-'+k).checked)document.querySelector('#v-'+k).click()")
        esp(2)
        foto(f"galeria/{n}", "#palco")
        for m in ("calor", "loop", "impedancia"):
            js(f"analisador.abrirMapa('{m}')")
            esp(7)
            foto(f"galeria/{n}-{m}", "#palco")
        js("analisador.abrirMapa('')")
    j.close()


if __name__ == "__main__":
    if sys.argv[1:2] == ["--galeria"]:
        galeria(sys.argv[2])
    elif sys.argv[1:2] == ["--esquema"]:
        esquema()
    else:
        principal()
        esquema()
