"""Responde no lugar do Claude com os textos de `respostas.json`: prints, PDFs e testes sem gastar o plano de ninguém."""
import json
import os
import re
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(AQUI, "respostas.json"), encoding="utf-8") as _f:
    DADOS = json.load(_f)
PADRAO = dict(decisao="aceito", texto="Ponto aceito automaticamente pelo exemplo, sem avaliação técnica.", acao="")


def ligar(demora=0.0, conectado=lambda: "pronto"):
    """Troca as funções de `analisador.ia` que falam com o Claude Code."""
    from analisador import analise, ia
    from analisador.idioma import atual

    def chamar(texto, web=False, limite=240, forte=False, grupo=""):
        time.sleep(demora)
        ia._usados.append("Claude Opus (exemplo)")
        if texto.startswith("Traduza para"):
            o = json.loads(texto[texto.index('\n\n{"1"'):])
            return json.dumps({"t": {k: DADOS["traducoes"].get(v, {}).get(atual(), v) for k, v in o.items()}}, ensure_ascii=False)
        if "consumo MAXIMO" in texto:
            return json.dumps(DADOS["consumo"], ensure_ascii=False)
        if "engenheiro senior" in texto:
            return json.dumps(DADOS["revisao"], ensure_ascii=False)
        if "engenheiro responsavel" in texto:
            pontos = []
            for n, t in re.findall(r"^(\d+)\. (.*)$", texto.split("<pontos>")[1], re.M):
                pontos.append(dict(next((d for k, d in DADOS["decisoes"].items() if k in t), PADRAO), n=int(n)))
            return json.dumps(dict(pontos=pontos, comentarios=DADOS["comentarios"]), ensure_ascii=False)
        if "PERGUNTA:" in texto:
            return DADOS["conversa"]["resposta"]
        return '{"campos": []}'

    ia.chamar = analise.chamar = chamar
    ia.achar = lambda: "exemplo"
    ia.abrir_terminal = lambda acao: None
    ia.situacao = lambda: {
        "pronto": dict(estado="pronto", conta="voce@exemplo.com", texto=ia.T("Claude conectado.")),
        "deslogado": dict(estado="deslogado", texto=ia.T("O Claude Code está instalado, mas sem conta conectada. O login é feito na página da Anthropic.")),
        "ausente": dict(estado="ausente", texto=ia.T("O Claude Code, programa oficial da Anthropic, não está instalado. É necessário um plano pago (Pro, Max ou outro) ou uma conta da API.")),
    }[conectado()]
