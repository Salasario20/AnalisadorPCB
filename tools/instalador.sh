#!/bin/sh
# Monta o instalador. Uso: tools/instalador.sh PASTA/runtime PASTA_DE_SAIDA
set -e
FONTE="$(cd "$(dirname "$0")/.." && pwd)"; RUNTIME="$(cd "$1" && pwd)"; mkdir -p "$2"; SAIDA="$(cd "$2" && pwd)"
VERSAO="$(sed -n 's/^VERSAO = "\(.*\)"/\1/p' "$FONTE/analisador/__init__.py")"
[ -f "$FONTE/analisador/nucleo.dll" ] || { echo "Falta analisador/nucleo.dll: rode tools/nativo.sh"; exit 1; }
PALCO="$(mktemp -d)"; mkdir "$PALCO/app"; export LANG=C.UTF-8 LC_ALL=C.UTF-8
(cd "$FONTE" && tar cf - --exclude=__pycache__ --exclude=web/fonte --exclude=libnucleo.so main.py analisador README.md CHANGELOG.md LICENSE AVISOS-DE-TERCEIROS.md) | tar xf - -C "$PALCO/app"
cp "$FONTE/docs/Analisador de PCB - Manual.pdf" "$PALCO/Manual.pdf"
cp "$FONTE/docs/PCB Analyzer - Manual (English).pdf" "$PALCO/Manual (English).pdf"
cp "$FONTE/docs/PCB Analyzer - Handbuch (Deutsch).pdf" "$PALCO/Handbuch (Deutsch).pdf"
makensis -V2 -DPALCO="$PALCO" -DFONTE="$FONTE" "$FONTE/tools/abridor.nsi"
makensis -V2 -DPALCO="$PALCO" -DFONTE="$FONTE" -DRUNTIME="$RUNTIME" -DSAIDA="$SAIDA" -DVERSAO="$VERSAO" "$FONTE/tools/instalador.nsi"
