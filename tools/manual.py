"""Gera os três manuais em PDF a partir de docs/manual*.html. Uso: python tools/manual.py"""
import os
import sys

from PySide6.QtCore import QMarginsF, QUrl
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWidgets import QApplication

DOCS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs"))
fila = [("manual.html", "Analisador de PCB - Manual.pdf"), ("manual.en.html", "PCB Analyzer - Manual (English).pdf"), ("manual.de.html", "PCB Analyzer - Handbuch (Deutsch).pdf")]
app, pagina = QApplication([sys.argv[0], "--no-sandbox"]), QWebEnginePage()
folha = QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Portrait, QMarginsF(18, 16, 18, 16), QPageLayout.Millimeter)


def proximo():
    if fila:
        pagina.load(QUrl.fromLocalFile(os.path.join(DOCS, fila[0][0])))
    else:
        app.quit()


pagina.loadFinished.connect(lambda ok: pagina.printToPdf(os.path.join(DOCS, fila[0][1]), folha))
pagina.pdfPrintingFinished.connect(lambda arq, ok: (print(fila.pop(0)[1], "ok" if ok else "FALHOU"), proximo()))
proximo()
app.exec()
