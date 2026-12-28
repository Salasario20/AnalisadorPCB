"""O que falta para completar a análise. Nada aqui é preenchido sozinho: só sugerido."""
from __future__ import annotations

from .idioma import T
from .checagens import Contexto, num
from .pecas import datasheet_de, sem_conexao


def listar(placa, geo, dados):
    ctx = Contexto(placa, geo, dados)
    saida = []

    def pede(alvo, campo, titulo, unidade, sem, sugestao="", ajuda="", ia=False, grupo="peca", estimado=0):
        saida.append(dict(estimado=estimado, grupo=grupo, alvo=alvo, campo=campo, titulo=titulo, unidade=unidade, sem=sem,
                          sugestao=sugestao, ajuda=ajuda, ia=ia))

    # só pede a tensão que alguma conta usa: entrada e saída dos reguladores
    usadas = {n for r in ctx.cat.refs("regulador") for n in placa.pecas[r].pinos.values()}
    for rede, v in sorted(ctx.cat.alimentacao.items()):
        if rede in usadas and ctx.tensao(rede) is None:
            de = ctx.cat.origem_alim.get(rede)
            pede(rede, "tensao", T("Tensão da rede {0}", rede), "V", T("O que depende dessa tensão fica Não avaliado"),
                 num(v, 2) if v is not None else "",
                 T("Sugestão: é a {0} antes do fusível ou ferrite", de) if de else T("O nome da rede não diz a tensão"), grupo="rede")
    for ref in ctx.cat.refs("regulador"):
        p = placa.pecas[ref]
        for campo, nome, un in (("theta", T("Resistência térmica (θJA)"), "°C/W"), ("tjmax", T("Temperatura máxima da junção"), "°C"), ("imax", T("Corrente máxima"), "mA")):
            v = ctx.dado_peca(ref, campo)
            if v is None or v[1] == "estimado pelo Claude":
                pede(ref, campo, T("{0} do {1} ({2})", nome, ref, p.valor), un, T("O aquecimento dele fica Não avaliado"), ajuda=T("Está no datasheet, na tabela térmica ou de limites"), ia=True, estimado=1e-3 if v else 0)
    for ref in ctx.cat.refs("micro", "can", "ci"):
        p = placa.pecas[ref]
        ds = datasheet_de(p.valor) or {}
        alim = [n for n in p.pinos.values() if n in ctx.cat.alimentacao]
        medida = alim and all(dados.get("redes", {}).get(n, {}).get("corrente") for n in alim)
        if alim and not medida and not ctx.dado_peca(ref, "consumo") and "consumo_pino" not in ds:
            pede(ref, "consumo", T("Consumo máximo do {0} ({1})", ref, p.valor), "mA", T("A corrente da placa é trocada pelo pior caso do fusível ou do regulador"),
                 ajuda=T("Ainda não conheço essa peça: digite ou deixe o Claude procurar no datasheet"), ia=True,
                 estimado=max((q["a"] for q in ctx.claude.get("consumos", {}).get(ref, {}).values()), default=0) or (1e-9 if ref in ctx.claude.get("consumos", {}) else 0))
    for ref in ctx.cat.refs("cristal"):
        if ctx.dado_peca(ref, "cl") is None and sum(1 for n in placa.pecas[ref].pinos.values() if not sem_conexao(n)) >= 2:
            pede(ref, "cl", T("Carga (CL) do cristal {0}", ref), "pF", T("Os capacitores do cristal ficam Não avaliados"), ajuda=T("Vem na página da compra ou no datasheet"), ia=False)
    for ref in ctx.cat.refs("ci"):
        if ctx.claude.get("pecas", {}).get(ref, {}).get("funcao"):
            continue
        saida.append(dict(estimado=0, grupo="aviso", alvo=ref, campo="", titulo=T("{0} ({1}) não identificado", ref, placa.pecas[ref].valor or T("sem valor")), unidade="",
                          sem=T("Entram só o desenho, o desacoplamento e o retorno"), sugestao="", ajuda=T("Preencha o campo Valor com o código da peça no programa da placa e salve de novo"), ia=False))
    return saida
