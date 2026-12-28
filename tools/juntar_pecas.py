"""Junta as peças convertidas num arquivo só, sem repetir as iguais. Uso: juntar_pecas.py PASTA_BIN saida.zip [copyright]"""
import hashlib
import json
import os
import sys
import zipfile

entra, sai = sys.argv[1:3]
indice, vistos, bruto = {}, {}, 0
with zipfile.ZipFile(sai, "w", zipfile.ZIP_LZMA) as z:
    for pasta, _, arqs in sorted(os.walk(entra)):
        for a in sorted(arqs):
            if not a.endswith(".bin"):
                continue
            c = os.path.join(pasta, a)
            if os.path.getsize(c) > 3_000_000:      # peça exageradamente detalhada: fica de fora, o KiCad instalado ainda serve
                print("grande demais:", c, os.path.getsize(c))
                continue
            b = open(c, "rb").read()
            h = hashlib.sha1(b).hexdigest()
            if h not in vistos:
                vistos[h] = str(len(vistos))
                z.writestr(vistos[h], b)
                bruto += len(b)
            indice[os.path.relpath(c, entra).replace(os.sep, "/")[:-4].lower()] = vistos[h]
    z.writestr("indice.json", json.dumps(indice, separators=(",", ":")))
    if len(sys.argv) > 3:
        z.write(sys.argv[3], "LICENCAS-KICAD.txt")
print(len(indice), "peças,", len(vistos), "diferentes,", bruto // 1048576, "MB viram", os.path.getsize(sai) // 1048576, "MB")
