"""Checagem de erros de projeto. Cada resultado traz valor, limite, motivo, fonte e como consertar."""
from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, field

from .idioma import T, Texto, fonte, numero, pt
from .pecas import ATIVOS, NOMES, Catalogo, _ordem, amperes, datasheet_de, eh_gnd, farads, ohms, queda_led, sem_conexao

OK, ATENCAO, FORA = "Conforme", "Atenção", "Fora"
# situação final, depois que cada ponto é julgado (ver analise.decidir)
CORRIGIR, ENSAIO, ACEITO, AVALIANDO, RECOMENDACAO = "Corrigir", "Ensaio", "Aceito", "Em avaliação", "Recomendação"
NAO_SE_APLICA, SEM_REF, NAO_AVALIADO = "Não se aplica", "Sem referência", "Não avaliado"
GRAVIDADE = {FORA: 0, CORRIGIR: 0, ATENCAO: 1, AVALIANDO: 1, RECOMENDACAO: 1, NAO_AVALIADO: 2, ENSAIO: 2, SEM_REF: 3, ACEITO: 4, OK: 5, NAO_SE_APLICA: 6}

# Regras práticas do programa. Sem norma por trás, por isso nunca viram "Fora".
REGRAS = {
    "desacoplamento_mm": 5.0,
    "esd_mm": 15.0,
    "cristal_mm": 10.0,
    "fenda_rapido_mm": 2.0,
    "fenda_comum_mm": 5.0,
}
PRATICA = "Critério de projeto (boa prática)"

GRUPOS = {
    "claude": "Revisão do circuito",
    "desacoplamento": "Desacoplamento da alimentação",
    "retorno": "Caminho de retorno pelo GND",
    "esd": "Proteção contra ESD",
    "largura": "Capacidade de corrente das trilhas",
    "regulador": "Dissipação térmica dos reguladores",
    "cristal": "Circuito do cristal",
    "can": "Terminação do CAN",
}


@dataclass
class Item:
    regra: str
    titulo: str
    veredito: str
    pecas: list = field(default_factory=list)
    redes: list = field(default_factory=list)
    valor: str = ""
    limite: str = ""
    etiqueta: str = "calculado"      # calculado, do datasheet, digitado, estimado, suposto
    motivo: str = ""
    conserto: str = ""
    fonte: str = ""
    x: float | None = None
    y: float | None = None
    lado: str = "topo"
    linha: list = field(default_factory=list)   # caminho a destacar [(x, y, camada)]
    id: str = ""
    justificativa: str = ""  # por que foi aceito
    ensaio: str = ""         # o que medir no protótipo
    aceite: bool = False     # aceito pelo responsável, não pela análise
    passa: bool = False      # passaria do limite, mas a conta usa número que só o Claude estimou
    y0: float = 0.0          # valor cru, para achar o pior de um grupo

    def __post_init__(self):
        for k in ("titulo", "valor", "limite", "motivo", "conserto", "fonte"):
            setattr(self, k, maiuscula(getattr(self, k)))
        self.etiqueta = origem(self.etiqueta)

    @property
    def chave(self):
        """Identifica o ponto. Se o valor medido muda, a decisão tomada antes deixa de valer."""
        return f"{self.regra}|{pt(self.titulo)}|{pt(self.valor)}"

    def json(self):
        return asdict(self)


# nome interno da origem -> como aparece na tela e no relatório
_ORIGENS = {"calculado": "Calculado", "do datasheet": "Datasheet", "lido pelo Claude": "Datasheet", "digitado": "Informado pelo usuário", "estimado": "Soma dos consumos máximos",
            "suposto": "Pior caso de projeto", "estimado pelo Claude": "Estimativa de projeto"}


def origem(e):
    return T(_ORIGENS.get(e, maiuscula(e)))


# símbolo que se escreve com minúscula não muda: µF, mm, pF
_SIMBOLO = re.compile(r"(µ|[munpk]?(m|A|V|W|F|H|Hz|s|Ω)\b)")


def maiuscula(t):
    if isinstance(t, Texto):
        return Texto(maiuscula(str(t)), maiuscula(t.pt))
    t = str(t or "")
    return t[:1].upper() + t[1:] if t[:1].islower() and not _SIMBOLO.match(t) else t


def num(v, casas=1):
    return numero(v, casas)


def amp(v):
    return num(v * 1000, 0) + " mA" if v < 0.995 else num(v, 2) + " A"


def capacidade(largura_mm, cobre_mm, delta_t, interna=False):
    """Corrente (A) pela IPC-2221: I = k · ΔT^0,44 · A^0,725, com a área em mil²."""
    area = (largura_mm / 0.0254) * (cobre_mm / 0.0254)
    return (0.024 if interna else 0.048) * delta_t ** 0.44 * area ** 0.725


def _v(dados, *chaves):
    d = dados
    for c in chaves:
        d = d.get(c) if isinstance(d, dict) else None
        if d is None:
            return None
    return d


class Contexto:
    """Junta placa, geometria, catálogo e o que foi digitado."""

    def __init__(self, placa, geo, dados):
        self.placa, self.geo, self.dados = placa, geo, dados
        self.cat = Catalogo(placa)
        self.ambiente = _v(dados, "ambiente") or 25.0
        # o que o Claude entendeu da placa completa o que falta; nunca passa por cima do nome da rede, do datasheet ou do digitado
        self.claude = c = dados.get("claude") or {}
        for ref, q in c.get("pecas", {}).items():
            if self.cat.tipo.get(ref) in ("ci", "outro") and q.get("tipo") and q["tipo"] not in ("ci", "outro"):
                self.cat.tipo[ref] = q["tipo"]
        for rede, q in c.get("redes", {}).items():
            if rede in placa._pads_por_rede and self.cat.alimentacao.get(rede) is None:
                self.cat.alimentacao[rede] = None
        for q in c.get("conversores", {}).values():
            for rede in (q["entrada"], q["saida"]):
                if rede in placa._pads_por_rede:
                    self.cat.alimentacao.setdefault(rede, None)

    def cobre_mm(self, camada):
        c = next((c for c in self.placa.camadas if c.nome == camada), None)
        base = c.espessura if c and c.espessura else 0.035
        return (_v(self.dados, "cobre_um") or base * 1000) / 1000

    def interna(self, camada):
        nomes = [c.nome for c in self.placa.cobres]
        return camada in nomes[1:-1]

    def tensao(self, rede):
        """(volts, etiqueta) ou None. Sem valor digitado, vale o que o nome da rede diz, marcado como suposto."""
        d = _v(self.dados, "redes", rede, "tensao")
        if d:
            return d["v"], d.get("origem", "digitado")
        v = self.cat.alimentacao.get(rede)
        if v is not None:
            return v, "suposto"
        q = self.claude.get("redes", {}).get(rede)
        return (q["v"], "estimado pelo Claude") if q else None

    def dado_peca(self, ref, campo):
        """(valor, etiqueta, fonte) do que foi digitado ou do datasheet conferido."""
        d = _v(self.dados, "pecas", ref, campo)
        if d:
            return d["v"], d.get("origem", "digitado"), fonte(d.get("fonte")) or T("informado pelo usuário")
        ds = datasheet_de(self.placa.pecas[ref].valor)
        if ds and campo in ds:
            return ds[campo][0], "do datasheet", fonte(ds[campo][1])
        q = self.claude.get("limites", {}).get(ref, {})
        return (q[campo], "estimado pelo Claude", T("Estimativa de projeto: {0}", q['motivo'])) if campo in q and campo != "motivo" else None

    def lados_regulador(self, ref):
        """(rede de entrada, rede de saída) pela tensão das redes ligadas."""
        redes = {n for n in self.placa.pecas[ref].pinos.values() if n in self.cat.alimentacao}
        com_v = []
        for n in redes:
            t = self.tensao(n)
            v = t[0] if t else self.cat.alimentacao[n]
            if v is not None:
                com_v.append((v, n))
        com_v.sort()
        return (com_v[-1][1], com_v[0][1]) if len(com_v) >= 2 and com_v[0][0] != com_v[-1][0] else (None, None)

    def corrente(self, rede, _vistos=()):
        """(ampères, etiqueta, explicação, completo) ou None."""
        d = _v(self.dados, "redes", rede, "corrente")
        if d:
            return d["v"], d.get("origem", "digitado"), T("corrente informada pelo usuário"), True
        if rede in _vistos:
            return None
        linhas, faltam = self.consumos(rede)
        if linhas and not faltam:
            dele = [x["ref"] for x in linhas if x.get("claude")]
            return (sum(x["a"] for x in linhas), "estimado pelo Claude" if dele else "estimado",
                    T("soma do consumo máximo dos componentes ligados à rede"), True)
        # faltou o consumo de alguma peça: vale o pior caso que a própria placa permite
        for ref in sorted({r for r, _ in self.cat.vizinhos(rede, "regulador")}):
            if self.lados_regulador(ref)[1] == rede:
                i = self.dado_peca(ref, "imax")
                if i:
                    return i[0], "suposto", T("pior caso: corrente máxima de saída do {0}", ref), True
        for ref in sorted({r for r, _ in self.cat.vizinhos(rede, "fusivel")}):
            i = amperes(self.placa.pecas[ref].valor)
            if i:
                return i, "suposto", T("pior caso: a corrente nominal do fusível {0}", ref), True
        return None


    def consumos(self, rede, _vistos=()):
        """O que puxa corrente da rede, sempre pelo máximo: ([{ref, a, texto, fonte}], [o que falta])."""
        t = self.tensao(rede)
        if not t:
            return [], [T("confirmar a tensão da rede {0}", rede)]
        v, linhas, faltam, leds = abs(t[0]), [], [], set()
        pecas, tipo = self.placa.pecas, self.cat.tipo

        def soma(ref, a, texto, fonte="", claude=False):
            linhas.append(dict(ref=ref, a=a, texto=texto, fonte=fonte, claude=claude))

        def do_claude(ref):
            q = self.claude.get("consumos", {}).get(ref)
            if not q:
                return False
            if rede in q:
                soma(ref, q[rede]["a"], pecas[ref].valor or ref, T("Estimativa de projeto: {0}", q[rede]['motivo']), True)
            return True         # ele conhece a peça e disse que ela não puxa desta rede

        def led_em(no, r):
            """LED ligado no nó, em série com o resistor r. O caminho pode ter vários LEDs e resistores (barra de LED)."""
            vz = [d for d, _ in self.cat.vizinhos(no, "led")]
            return bool(vz) and (vz[0] in leds or serie([r], no) or True)

        def serie(partes, no):
            """Segue o caminho em série a partir do nó até o GND, a alimentação ou um pino, e soma a corrente dele uma vez só."""
            fim = 0.0
            while no and not eh_gnd(no):
                if no in self.cat.alimentacao:
                    fim = abs((self.tensao(no) or (0,))[0])
                    break
                la = [q for q, _ in self.cat.na_rede.get(no, []) if q not in partes]
                if any(tipo[q] not in ("led", "resistor", "capacitor", "teste") for q in la):
                    break           # pino, transistor ou conector: vale como a volta para o GND
                segue = sorted((q for q in la if tipo[q] in ("led", "resistor")), key=lambda q: (tipo[q] != "led", _ordem(q)))
                if not segue:
                    break
                leds.update(q for q in segue if tipo[q] == "led")
                partes.append(segue[0])
                no = outro(segue[0], no)
            ls = [q for q in partes if tipo[q] == "led"]
            rs = {q: ohms(pecas[q].valor) for q in partes if tipo[q] == "resistor"}
            if not ls or not all(rs.values()) or not sum(rs.values()):
                return False
            leds.update(ls)
            q, ohm, r = sum(queda_led(pecas[d].valor) for d in ls), sum(rs.values()), next(iter(rs))
            soma(ls[0], max(v - fim - q, 0) / ohm, T("LED com {0} de {1}, aceso continuamente", r, pecas[r].valor) if len(ls) == 1 else T("{0} LEDs em série com {1} de {2}, acesos continuamente", len(ls), r, pecas[r].valor),
                 T("Cálculo: ({0} V - {1} V de queda mínima no LED) / {2} Ω", num(v - fim, 2), num(q), num(ohm, 0)))
            linhas[-1].update(leds=ls, resistores=rs, v=v - fim)
            return True

        def outro(ref, no):
            r = [n for n in pecas[ref].pinos.values() if n != no and not sem_conexao(n)]
            return r[0] if len(r) == 1 else None

        for ref in sorted({r for r, _ in self.cat.na_rede.get(rede, [])}):
            tp = tipo[ref]
            if tp in ("micro", "can", "ci"):
                d = _v(self.dados, "pecas", ref, "consumo")
                ds = datasheet_de(pecas[ref].valor) or {}
                por_pino = [ds["consumo_pino"][p] for p, n in pecas[ref].pinos.items() if n == rede and p in ds.get("consumo_pino", {})]
                nome = pecas[ref].valor
                cl = self.claude.get("consumos", {}).get(ref, {})
                if d and len(cl) > 1 and rede in cl and rede != max(cl, key=lambda n: cl[n]["a"]):
                    do_claude(ref)          # o datasheet dá um número só: ele vale para a rede principal da peça
                elif d:
                    soma(ref, d["v"], nome, fonte(d.get("fonte")) or T("informado pelo usuário"))
                elif por_pino:
                    soma(ref, sum(x[0] for x in por_pino), nome, fonte(por_pino[0][1]))
                elif "consumo" in ds:
                    soma(ref, ds["consumo"][0], nome, fonte(ds["consumo"][1]))
                elif not do_claude(ref):
                    faltam.append(T("consumo do {0} ({1})", ref, nome))
                if tp == "micro":
                    # LEDs acesos pelos pinos do micro saem desta mesma alimentação
                    for n in sorted(set(pecas[ref].pinos.values())):
                        if n == rede or eh_gnd(n) or sem_conexao(n) or n in self.cat.alimentacao:
                            continue
                        for r, _ in self.cat.vizinhos(n, "resistor"):
                            no = outro(r, n)
                            if no and not eh_gnd(no) and no not in self.cat.alimentacao:
                                led_em(no, r)
                        for d2, _ in self.cat.vizinhos(n, "led"):
                            no = outro(d2, n)
                            for r, _ in self.cat.vizinhos(no, "resistor") if no and not eh_gnd(no) else ():
                                led_em(no, r)
            elif tp == "resistor":
                no, ohm = outro(ref, rede), ohms(pecas[ref].valor)
                if no and led_em(no, ref):
                    continue
                if ohm and ohm >= 1000:
                    soma(ref, v / ohm, T("resistor de {0}, no pior caso", pecas[ref].valor), T("Cálculo: {0} V / {1} Ω", num(v, 2), num(ohm, 0)))
                elif no not in self.cat.alimentacao or no not in _vistos:
                    faltam.append(T("o que passa pelo {0} ({1})", ref, pecas[ref].valor))
            elif tp == "led":
                if ref not in leds and not serie([ref], outro(ref, rede)):
                    faltam.append(T("corrente do {0}", ref))
            elif tp in ("regulador", "chaveado", "fusivel", "indutor"):
                if tp == "chaveado":
                    q = self.claude.get("conversores", {}).get(ref)
                    if not q or q["saida"] in _vistos:
                        if not q:
                            faltam.append(T("o que o {0} puxa", ref))
                        continue
                    ts = self.tensao(q["saida"])
                    if q["entrada"] != rede:
                        continue
                    l2, f2 = self.consumos(q["saida"], (*_vistos, rede)) if ts else ([], [T("confirmar a tensão da rede {0}", q['saida'])])
                    faltam += [x for x in f2 if x not in faltam]
                    if l2:
                        w = abs(ts[0]) * sum(x["a"] for x in l2)
                        soma(ref, w / q["eficiencia"] / v, T("alimenta a rede {0}", q['saida']), T("Cálculo: {0} W na saída, com rendimento de {1} % (estimativa de projeto)", num(w, 2), num(q['eficiencia'] * 100, 0)), True)
                    continue
                if tp == "regulador":
                    ent, sai = self.lados_regulador(ref)
                    if sai == rede:
                        continue
                else:
                    sai = outro(ref, rede)
                if not sai or sai in _vistos or sai not in self.cat.alimentacao:
                    continue
                # rede sem tensão confirmada do outro lado do fusível herda a desta
                dig = _v(self.dados, "redes", sai, "corrente")
                if dig:
                    soma(ref, dig["v"], T("alimenta a rede {0}", sai), T("corrente informada pelo usuário"))
                    continue
                if tp != "regulador" and not self.tensao(sai):
                    if self.cat.vizinhos(sai, "conector"):
                        continue        # é o lado de onde a energia vem
                    faltam.append(T("confirmar a tensão da rede {0}", sai))
                    continue
                l2, f2 = self.consumos(sai, (*_vistos, rede))
                faltam += [x for x in f2 if x not in faltam]
                if l2:
                    soma(ref, sum(x["a"] for x in l2), T("alimenta a rede {0}", sai), T("Soma do consumo da rede de saída"), any(x.get("claude") for x in l2))
            elif tp in ("transistor", "diodo", "outro") and not do_claude(ref):
                faltam.append(T("o que passa pelo {0} ({1})", ref, pecas[ref].valor))
        if self.claude.get("consumos") and linhas:
            # ele olhou a placa inteira e listou quem puxa: diodo de sinal, ferrite e resistor pequeno que ficaram de fora não seguram o veredito
            miudos = [x for x in faltam if pt(x).startswith(("o que passa pelo ", "corrente do "))]
            if miudos:
                faltam = [x for x in faltam if x not in miudos]
                linhas[0]["claude"] = linhas[0]["claude"] or not any(x["claude"] for x in linhas)
        return linhas, faltam

    def cargas_externas(self, rede):
        """Conectores internos na rede: o que for ligado neles não entra na soma."""
        return sorted({r for r, _ in self.cat.vizinhos(rede, "conector") if _conector_interno(self.placa.pecas[r])})


# ------------------------------------------------------------------ regras

def _grupos_de_pinos(placa, ref, rede):
    """Pinos da mesma rede que ficam juntos (até 2,5 mm) contam como um ponto de alimentação."""
    pads = [p for p in placa.pads_de(ref) if p.rede == rede]
    grupos = []
    for p in pads:
        for g in grupos:
            if any(math.hypot(p.x - q.x, p.y - q.y) <= 2.5 for q in g):
                g.append(p)
                break
        else:
            grupos.append([p])
    return grupos


def _capacitores(ctx, rede, minimo=0.0):
    saida = []
    for ref, _ in ctx.cat.vizinhos(rede, "capacitor"):
        p = ctx.placa.pecas[ref]
        c = farads(p.valor)
        if any(eh_gnd(n) for n in p.pinos.values()) and (c is None or c >= max(minimo, 5e-9)):
            saida.append((ref, c, [q for q in ctx.placa.pads_de(ref) if q.rede == rede]))
    return saida


def desacoplamento(ctx):
    lim = REGRAS["desacoplamento_mm"]
    for ref in ctx.cat.refs(*ATIVOS):
        p = ctx.placa.pecas[ref]
        t = ctx.cat.tipo[ref]
        redes = sorted({n for n in p.pinos.values() if n in ctx.cat.alimentacao})
        ent, sai = ctx.lados_regulador(ref) if t == "regulador" else (None, None)
        for rede in redes:
            exige = None
            if rede == ent:
                exige = ctx.dado_peca(ref, "cin")
            elif rede == sai:
                exige = ctx.dado_peca(ref, "cout")
            caps = _capacitores(ctx, rede, exige[0] if exige else 0)
            for g in _grupos_de_pinos(ctx.placa, ref, rede):
                pinos = ", ".join(sorted({q.pino for q in g}, key=lambda s: (len(s), s)))
                nome = T("{0} pinos {1} ({2})", ref, pinos, rede) if "," in pinos else T("{0} pino {1} ({2})", ref, pinos, rede)
                x, y = sum(q.x for q in g) / len(g), sum(q.y for q in g) / len(g)
                base = dict(pecas=[ref], redes=[rede], x=x, y=y, lado=p.lado)
                if not caps:
                    if exige:
                        yield Item("desacoplamento", nome, FORA, valor=T("Nenhum capacitor adequado"), limite=T("{0} µF ou mais", num(exige[0] * 1e6, 2)),
                                   etiqueta="do datasheet", fonte=exige[2],
                                   motivo=T("O datasheet exige esse capacitor para a estabilidade da malha de controle do regulador. Não há capacitor com esse valor entre a rede e o GND."),
                                   conserto=T("Colocar um capacitor cerâmico X5R ou X7R de no mínimo {0} µF junto ao pino.", num(exige[0] * 1e6, 2)), **base)
                    else:
                        yield Item("desacoplamento", nome, ATENCAO, valor=T("Nenhum capacitor na rede"), limite=T("1 capacitor a até {0} mm", num(lim)), fonte=T(PRATICA),
                                   motivo=T("Não há capacitor de desacoplamento entre esta rede e o GND. Os transitórios de corrente do CI provocam afundamento da tensão no pino de alimentação."),
                                   conserto=T("Adicionar capacitor cerâmico de 100 nF entre o pino e o GND, junto ao CI, conforme a recomendação do fabricante."), **base)
                    continue
                melhor = None
                perto = sorted((min(math.hypot(a.x - b.x, a.y - b.y) for a in g for b in pads), k) for k, (_, _, pads) in enumerate(caps))
                for reta, k in perto:
                    if melhor and reta >= melhor[0]:
                        break
                    cref, c, pads = caps[k]
                    rota = ctx.geo.rota(rede, g, pads)
                    d = rota.comprimento if rota else reta
                    if melhor is None or d < melhor[0]:
                        melhor = (d, cref, c, rota, reta)
                d, cref, c, rota, reta = melhor
                como = T("de distância pela trilha") if rota else T("de distância em linha reta")
                bom = d <= lim
                base["pecas"] = [ref, cref]
                yield Item("desacoplamento", nome, OK if bom else ATENCAO, valor=T("{0} a {1} mm {2}", cref, num(d), como), limite=T("Até {0} mm", num(lim)), fonte=T(PRATICA),
                           motivo=(T("O {0} ({1}) está próximo do pino e fornece a corrente dos transitórios do CI com baixa indutância de conexão.", cref, ctx.placa.pecas[cref].valor) if bom else
                                   T("O capacitor de desacoplamento mais próximo é o {0} ({1}). A indutância da trilha até ele limita a corrente disponível nos transitórios rápidos e aumenta a ondulação da tensão no pino de alimentação.", cref, ctx.placa.pecas[cref].valor)),
                           conserto="" if bom else (T("Reposicionar o {0} junto ao pino ou adicionar um capacitor de 100 nF nesse ponto, com o terminal de GND ligado ao plano por via próxima.", cref)),
                           linha=rota.pontos if rota else [], **base)


_RAPIDO = re.compile(r"USB|D[+-]|_D[PM]\b|\bD[PM]\b|CLK|SCK|MOSI|MISO|SDIO|QSPI|ETH|RMII|MDI|HDMI|LVDS|CAN[HL]", re.I)


def classe_do_sinal(ctx, rede):
    """'cristal', 'rapido', 'lento' ou 'comum'."""
    tipos = {ctx.cat.tipo[r] for r, _ in ctx.cat.na_rede.get(rede, [])}
    if "cristal" in tipos:
        return "cristal"
    if "led" in tipos or "chave" in tipos and "can" not in tipos:
        return "lento"
    if _RAPIDO.search(rede) or "esd" in tipos and "conector" in tipos or "can" in tipos and "conector" in tipos:
        return "rapido"
    if not tipos & {"micro", "can", "ci", "conector", "transistor"} or len(ctx.cat.na_rede.get(rede, [])) < 2:
        return "lento"
    if "micro" in tipos and tipos <= {"micro", "resistor"}:
        return "lento"
    return "comum"


def retorno(ctx):
    certos, todos = [], list(_retorno(ctx))
    sem = [i for i in todos if pt(i.valor) == "Sem plano de GND de referência"]
    if len(sem) > 12:           # a mesma frase centenas de vezes não ajuda ninguém
        todos = [i for i in todos if pt(i.valor) != "Sem plano de GND de referência"]
        um = sem[0]
        um.titulo, um.pecas = T("{0} redes sem plano de GND na camada adjacente", len(sem)), []
        um.redes = [r for i in sem[:60] for r in i.redes]
        todos.append(um)
    # em placa de duas camadas sem plano inteiro, dezenas de sinais comuns repetem a mesma observação
    abertos = [i for i in todos if i.veredito == ATENCAO and "(sinal comum)" in pt(i.titulo)]
    if len(abertos) > 8:
        todos = [i for i in todos if i not in abertos]
        um = max(abertos, key=lambda i: i.y0)
        um.titulo, um.valor = T("{0} redes de sinal comum com interrupção do GND", len(abertos)), T("Pior caso: {0}, com {1} mm sem GND adjacente", um.redes[0], num(um.y0))
        um.pecas, um.redes = [], [r for i in sorted(abertos, key=lambda i: -i.y0)[:60] for r in i.redes]
        todos.append(um)
    for i in todos:
        if i.veredito == OK and "(sinal comum)" in pt(i.titulo):
            certos.append(i)
        else:
            yield i
    if len(certos) <= 25:
        yield from certos
        return
    pior = max(certos, key=lambda i: i.y0)
    pior.titulo = T("{0} redes de sinal comum", len(certos))
    pior.valor = T("Pior caso: {0}, com {1} mm sem GND adjacente", pior.redes[0], num(pior.y0))
    yield pior


def _retorno(ctx):
    classes = {r: classe_do_sinal(ctx, r) for r in ctx.placa.redes if not eh_gnd(r) and r not in ctx.cat.alimentacao and ctx.geo.comprimento(r)}
    ctx.geo.preparar_sem_gnd([r for r, c in classes.items() if c != "lento"])
    for rede, cl in classes.items():
        base = dict(redes=[rede], pecas=sorted({r for r, _ in ctx.cat.na_rede.get(rede, [])}))
        if cl == "lento":
            continue
        m = ctx.geo.sem_gnd(rede)
        if m is None:
            yield Item("retorno", T("Rede {0}", rede), NAO_AVALIADO, valor=T("Sem plano de GND de referência"), limite="", fonte="",
                       motivo=T("A camada adjacente não possui plano de GND contínuo que sirva de referência para a corrente de retorno."),
                       conserto=T("Preencher a camada adjacente com plano de GND."), **base)
            continue
        total, maior, pontos, cam = m
        lim = REGRAS["fenda_comum_mm" if cl == "comum" else "fenda_rapido_mm"]
        x = y = None
        if pontos:
            x, y = pontos[len(pontos) // 2][:2]
        else:
            t = ctx.placa.trilhas_de(rede)[0]
            x, y = (t.x1 + t.x2) / 2, (t.y1 + t.y2) / 2
            cam = t.camada
        lado = "base" if ctx.placa.cobres and cam == ctx.placa.cobres[-1].nome and len(ctx.placa.cobres) > 1 else "topo"
        bom = maior <= lim
        base["y0"] = maior
        nome_cl = {"rapido": T("Rede {0} (sinal rápido)", rede), "cristal": T("Rede {0} (sinal do cristal)", rede), "comum": T("Rede {0} (sinal comum)", rede)}[cl]
        yield Item("retorno", nome_cl, OK if bom else ATENCAO,
                   valor=T("Maior trecho sem GND adjacente: {0} mm ({1} mm de trilha no total)", num(maior), num(ctx.geo.comprimento(rede))), limite=T("Até {0} mm", num(lim)), fonte=T(PRATICA),
                   motivo=(T("Há GND contínuo sob a trilha ou ao lado dela, e a corrente de retorno segue próxima ao sinal, com laço de pequena área.") if bom else
                           T("Neste trecho não há GND na camada oposta nem ao lado da trilha. A corrente de retorno precisa contornar a descontinuidade, o que aumenta a área do laço, a emissão radiada e a suscetibilidade a ruído.")
                           + (T(" Em USB Full Speed (12 Mb/s) o efeito é reduzido; em High Speed (480 Mb/s) é crítico.") if "USB" in rede.upper() or "esd" in {ctx.cat.tipo[r] for r in base["pecas"]} else "")),
                   conserto="" if bom else T("Eliminar a interrupção do plano de GND na camada oposta ou completar o GND ao lado desta trilha."),
                   x=x, y=y, lado=lado, linha=[(a, b, cam) for a, b, *_ in pontos], **base)


def _conector_interno(p):
    return bool(re.search(r"PinHeader|HEADER|PinSocket|Tag-?Connect|IDC|FMC|Mezz|B2B|SODIMM|DDR|M\\.2|PMOD|JTAG", f"{p.encapsulamento} {p.valor}", re.I) or len(p.pinos) > 80)


def esd(ctx):
    lim = REGRAS["esd_mm"]
    for ref in ctx.cat.refs("conector"):
        p = ctx.placa.pecas[ref]
        redes = sorted({n for n in p.pinos.values() if not eh_gnd(n) and not sem_conexao(n) and n not in ctx.cat.alimentacao})
        if not redes:
            continue
        if _conector_interno(p):
            q = ctx.placa.pads_de(ref)
            yield Item("esd", f"{ref} ({p.valor})", NAO_SE_APLICA, pecas=[ref], valor=T("Conector interno"), fonte=T(PRATICA),
                       motivo=T("Conector de uso interno ou de gravação, sem acesso do usuário final. A proteção contra ESD não é exigida nesta condição."),
                       x=q[0].x, y=q[0].y, lado=p.lado)
            continue
        nus = []
        for rede in redes:
            meus = [q for q in ctx.placa.pads_de(ref) if q.rede == rede]
            prot = sorted({r for r, _ in ctx.cat.vizinhos(rede, "esd")})
            cis = sorted({r for r, _ in ctx.cat.vizinhos(rede, "micro", "can", "ci")})
            base = dict(redes=[rede], x=meus[0].x, y=meus[0].y, lado=p.lado)
            titulo = T("{0} pino {1} ({2})", ref, meus[0].pino, rede)
            if not prot:
                if cis:
                    nus.append((meus[0].pino, rede, cis))
                continue
            melhor = None
            for r in prot:
                alvo = [q for q in ctx.placa.pads_de(r) if q.rede == rede]
                rota = ctx.geo.rota(rede, meus, alvo)
                d = rota.comprimento if rota else min(math.hypot(a.x - b.x, a.y - b.y) for a in meus for b in alvo)
                if melhor is None or d < melhor[0]:
                    melhor = (d, r, rota)
            d, r, rota = melhor
            antes = True
            for c in cis:
                rc = ctx.geo.rota(rede, meus, [q for q in ctx.placa.pads_de(c) if q.rede == rede])
                if rc and rc.comprimento < d:
                    antes = False
            bom = d <= lim and antes
            motivo = T("O {0} está entre o conector e o circuito e desvia a descarga para o GND antes que ela atinja os CIs.", r)
            if not antes:
                motivo = T("O sinal chega ao {0} antes de passar pelo {1}. Nessa disposição a descarga atinge o CI antes do supressor.", ', '.join(cis), r)
            elif not bom:
                motivo = T("O {0} está corretamente posicionado antes do CI, mas a indutância do trecho até ele eleva a tensão residual durante a descarga.", r)
            yield Item("esd", titulo, OK if bom else ATENCAO, pecas=[ref, r, *cis], valor=T("{0} a {1} mm do conector", r, num(d)), limite=T("Até {0} mm, antes do CI", num(lim)),
                       fonte=T(PRATICA), motivo=motivo, conserto="" if bom else T("Aproximar o {0} do conector {1} e rotear a trilha pelo terminal dele antes do CI.", r, ref),
                       linha=rota.pontos if rota else [], **base)
        if nus:
            q = ctx.placa.pads_de(ref)
            cis = sorted({c for _, _, cs in nus for c in cs})
            um = len(nus) == 1
            lista = ", ".join(a for a, _, _ in nus[:8]) + (T(" e mais {0}", len(nus) - 8) if len(nus) > 8 else "")
            yield Item("esd", T("{0}: pino {1} ({2})", ref, lista, nus[0][1]) if um else T("{0}: pinos {1}", ref, lista), ATENCAO, pecas=[ref, *cis], redes=[r for _, r, _ in nus][:40],
                       valor=T("{0} sinal sem proteção", len(nus)) if um else T("{0} sinais sem proteção", len(nus)), limite=T("Supressor na entrada"), fonte=T(PRATICA),
                       motivo=(T("Este sinal externo está ligado diretamente ao {0}.", ', '.join(cis[:4])) if um else T("Estes sinais externos estão ligados diretamente ao {0}.", ', '.join(cis[:4]))) + T(" Uma descarga eletrostática no conector é aplicada integralmente ao CI."),
                       conserto=T("Adicionar supressor de ESD entre cada um desses sinais e o GND, junto ao conector {0}.", ref),
                       x=q[0].x, y=q[0].y, lado=p.lado)


def largura(ctx):
    for rede in sorted(ctx.cat.alimentacao):
        if not ctx.geo.comprimento(rede):
            continue
        fontes = {r for r, _ in ctx.cat.vizinhos(rede, "conector", "fusivel", "indutor")}
        for r, _ in ctx.cat.vizinhos(rede, "regulador"):
            if ctx.lados_regulador(r)[1] == rede:
                fontes = {r}
        fontes = {r for r in fontes if not _conector_interno(ctx.placa.pecas[r])}
        # a fonte mais "de cima": fusível ou regulador na frente do conector quando houver os dois
        fus = {r for r in fontes if ctx.cat.tipo[r] in ("fusivel", "indutor")}
        cons = {r for r in fontes if ctx.cat.tipo[r] == "conector"}
        orig = cons or fus or fontes
        cargas = {r for r, _ in ctx.cat.na_rede.get(rede, []) if ctx.cat.tipo[r] in (*ATIVOS, "fusivel", "indutor", "conector")} - orig
        cargas = {r for r in cargas if not _conector_interno(ctx.placa.pecas[r])}
        pior = None
        for c in sorted(cargas):
            rota = ctx.geo.rota(rede, [q for o in orig for q in ctx.placa.pads_de(o) if q.rede == rede],
                                [q for q in ctx.placa.pads_de(c) if q.rede == rede])
            if rota and rota.menor_largura and (pior is None or rota.menor_largura < pior[0]):
                pior = (rota.menor_largura, c, rota)
        if pior is None:
            ls = ctx.geo.larguras(rede)
            t = min(ctx.placa.trilhas_de(rede), key=lambda t: t.largura)
            larg, destino, linha, onde = ls[0], None, [], ((t.x1 + t.x2) / 2, (t.y1 + t.y2) / 2)
            cam = t.camada
        else:
            larg, destino, rota = pior
            linha, onde = rota.pontos, rota.ponto_estreito
            cam = next((c for _, _, c in rota.pontos if c != "pad"), ctx.placa.cobres[0].nome)
        cu, interna = ctx.cobre_mm(cam), ctx.interna(cam)
        c10, c30 = capacidade(larg, cu, 10, interna), capacidade(larg, cu, 30, interna)
        trecho = T("de {0} até {1}", ', '.join(sorted(orig)), destino) if destino else T("na rede")
        base = dict(redes=[rede], pecas=sorted(orig | ({destino} if destino else set())), x=onde[0], y=onde[1], linha=linha,
                    limite=T("{0} para elevação de 10 °C", amp(c10)), fonte="IPC-2221")
        corr = ctx.corrente(rede)
        val = T("Menor largura: {0} mm ({1})", num(larg, 2), trecho)
        if corr is None:
            yield Item("largura", T("Rede {0}", rede), NAO_AVALIADO, valor=val,
                       motivo=T("O trecho suporta {0} com elevação de 10 °C. A corrente da rede não foi determinada.", amp(c10)),
                       conserto=T("Medir a corrente da rede e confirmar que fica abaixo de {0}.", amp(c10)), **base)
            continue
        i, et, exp, completo = corr
        val += T("; corrente {0}", amp(i))
        nota = "" if completo else T(" A soma não inclui todos os componentes da rede.")
        if i <= c10:
            v = OK if completo else NAO_AVALIADO
            mot = T("O trecho mais estreito suporta a corrente total da rede ({0}).{1}", exp, nota)
            cons_txt = "" if completo else T("Medir a corrente da rede e confirmar que fica abaixo de {0}.", amp(c10))
        else:
            v = FORA if i > c30 and et not in ("suposto", "estimado pelo Claude") else ATENCAO
            mot = (T("No trecho mais estreito, {0} provoca elevação superior a {1} °C ({2}). O cálculo considera a corrente total da rede nesse trecho.{3}", amp(i), 30 if i > c30 else 10, exp, nota))
            cons_txt = T("Alargar o trecho para pelo menos {0} mm ou distribuir a rede por plano de cobre.", num(_largura_para(i, cu, interna), 2))
        yield Item("largura", T("Rede {0}", rede), v, passa=i > c30 and et == "estimado pelo Claude", valor=val, etiqueta=et, motivo=mot, conserto=cons_txt, **base)


def _largura_para(i, cu, interna):
    k = 0.024 if interna else 0.048
    area = (i / (k * 10 ** 0.44)) ** (1 / 0.725)
    return math.ceil(area * 0.0254 / (cu / 0.0254) * 20) / 20


def regulador(ctx):
    for ref in ctx.cat.refs("regulador"):
        p = ctx.placa.pecas[ref]
        base = dict(pecas=[ref], x=p.x, y=p.y, lado=p.lado)
        titulo = f"{ref} ({p.valor})"
        ent, sai = ctx.lados_regulador(ref)
        ve, vs = ctx.tensao(ent) if ent else None, ctx.tensao(sai) if sai else None
        th, tj = ctx.dado_peca(ref, "theta"), ctx.dado_peca(ref, "tjmax")
        falta = []
        if not ve or not vs:
            falta.append(T("as tensões de entrada e de saída"))
        if not th:
            falta.append(T("a resistência térmica (θJA) do encapsulamento"))
        if not tj:
            falta.append(T("a temperatura máxima da junção"))
        if falta:
            yield Item("regulador", titulo, NAO_AVALIADO, valor=T("Dados insuficientes para o cálculo"), redes=[n for n in (ent, sai) if n],
                       motivo=T("O cálculo da temperatura de junção requer {0}.", '; '.join(map(str, falta))), conserto=T("Medir a temperatura do encapsulamento em carga máxima."), **base)
            continue
        base["redes"] = [ent, sai]
        dv = ve[0] - vs[0]
        vmax = ctx.dado_peca(ref, "vinmax")
        if vmax and ve[0] > vmax[0]:
            yield Item("regulador", T("{0}: tensão de entrada", titulo), ATENCAO if ve[1] == "estimado pelo Claude" else FORA, passa=ve[1] == "estimado pelo Claude", valor=T("{0} V", num(ve[0], 2)), limite=T("Até {0} V", num(vmax[0], 2)), etiqueta=vmax[1], fonte=vmax[2],
                       motivo=T("A tensão de entrada excede o valor máximo especificado para o componente."), conserto=T("Substituir o regulador ou reduzir a tensão de entrada."), **base)
        i_termico = (tj[0] - ctx.ambiente) / (th[0] * dv) if dv > 0 else math.inf
        imax = ctx.dado_peca(ref, "imax")
        corr = ctx.corrente(sai)
        limite = T("Junção até {0} °C", num(tj[0], 0))
        fonte_t = f"{th[2]}; {tj[2]}"
        real = corr and corr[1] != "suposto"
        if not real:
            aperta = imax and i_termico < imax[0]
            mot = (T("O regulador dissipa a queda de {0} V para {1} V. Com θJA de {2} °C/W e ambiente de {3} °C, o limite térmico é atingido em {4}", num(ve[0], 2), num(vs[0], 2), num(th[0]), num(ctx.ambiente, 0), amp(i_termico)))
            mot += (T(", abaixo da corrente nominal de {0}.", amp(imax[0])) if aperta else ".")
            yield Item("regulador", titulo, ATENCAO if aperta else NAO_AVALIADO, valor=T("Limite térmico: {0}", amp(i_termico)), limite=limite, etiqueta="calculado", fonte=fonte_t,
                       motivo=mot + T(" A corrente de saída não foi determinada."),
                       conserto=T("Medir a corrente de saída. Acima de {0}, ampliar a área de cobre ligada aos terminais ou adotar encapsulamento de menor resistência térmica.", amp(i_termico * 0.7)), **base)
            continue
        i, et, exp, completo = corr
        if "estimado pelo Claude" in (ve[1], vs[1], th[1], tj[1]):
            et = "estimado pelo Claude"
        w = dv * i
        t, passa = ctx.ambiente + w * th[0], False
        acima = imax and i > imax[0]
        if t > tj[0] or acima:
            # número estimado pelo Claude pede para conferir, mas não reprova
            v = ATENCAO if (passa := "estimado pelo Claude" in (et, ve[1], vs[1], th[1], tj[1], imax[1] if imax else "")) else FORA
        elif t > ctx.ambiente + 0.7 * (tj[0] - ctx.ambiente):
            v = ATENCAO
        else:
            v = OK if completo else NAO_AVALIADO
        pelo_nome = "" if "suposto" in (ve[1], vs[1]) else ""
        mot = T("Queda de {0} V com {1} resulta em {2} W dissipados. Com θJA de {3} °C/W, a junção opera {4} °C acima do ambiente ({5}). O limite térmico corresponde a {6}.{7}", num(dv, 2), amp(i), num(w, 2), num(th[0]), num(w * th[0], 0), exp, amp(i_termico), pelo_nome)
        if acima:
            mot += T(" A corrente excede o máximo do componente, {0}.", amp(imax[0]))
        if not completo:
            mot += T(" A soma não inclui todos os componentes da rede.")
        if et == "estimado pelo Claude" and v != OK:
            mot += T(" O cálculo utiliza valores estimados em projeto.")
        yield Item("regulador", titulo, v, valor=T("Junção a {0} °C com {1}", num(t, 0), amp(i)), limite=limite, etiqueta=et, fonte=fonte_t, motivo=mot, passa=passa,
                   conserto="" if v == OK else T("Ampliar a área de cobre ligada aos terminais, reduzir a tensão de entrada ou adotar encapsulamento de menor resistência térmica."), **base)


def cristal(ctx):
    lim = REGRAS["cristal_mm"]
    for ref in ctx.cat.refs("cristal"):
        p = ctx.placa.pecas[ref]
        redes = sorted({n for n in p.pinos.values() if not eh_gnd(n) and not sem_conexao(n) and n not in ctx.cat.alimentacao})
        cargas = []
        for rede in redes:
            meus = [q for q in ctx.placa.pads_de(ref) if q.rede == rede]
            alvos = [q for r, _ in ctx.cat.vizinhos(rede, "micro", "ci", "can") for q in ctx.placa.pads_de(r) if q.rede == rede]
            for c, _ in ctx.cat.vizinhos(rede, "capacitor"):
                v = farads(ctx.placa.pecas[c].valor)
                if v and any(eh_gnd(n) for n in ctx.placa.pecas[c].pinos.values()):
                    cargas.append((c, v))
            if not alvos:
                continue
            rota = ctx.geo.rota(rede, meus, alvos)
            if not rota:
                continue
            bom = rota.comprimento <= lim
            yield Item("cristal", T("{0} até o CI ({1})", ref, rede), OK if bom else ATENCAO, pecas=[ref], redes=[rede], valor=T("{0} mm de trilha", num(rota.comprimento)), limite=T("Até {0} mm", num(lim)),
                       fonte=T("{0}; nota de aplicação AN2867 (ST)", T(PRATICA)),
                       motivo=(T("Trilha curta, com baixa capacitância parasita.") if bom else
                               T("O circuito oscilador opera com alta impedância. O comprimento da trilha acrescenta capacitância parasita, desloca a frequência e aumenta o acoplamento de ruído.")),
                       conserto="" if bom else T("Aproximar o {0} e os capacitores de carga dos pinos do CI, com plano de GND contínuo sob o circuito.", ref),
                       x=meus[0].x, y=meus[0].y, lado=p.lado, linha=rota.pontos)
        if len(redes) == 2:
            base = dict(pecas=[ref, *[c for c, _ in cargas]], redes=redes, x=p.x, y=p.y, lado=p.lado)
            if len(cargas) >= 2:
                a, b = cargas[0][1], cargas[1][1]
                cl = a * b / (a + b) + 5e-12
                alvo = ctx.dado_peca(ref, "cl")
                val = T("{0} e {1} resultam em {2} pF", cargas[0][0], cargas[1][0], num(cl * 1e12))
                if alvo:
                    dif = abs(cl - alvo[0]) / alvo[0]
                    v = OK if dif <= 0.25 else ATENCAO
                    yield Item("cristal", T("{0}: capacitores de carga", ref), v, valor=val, limite=T("{0} pF (CL do cristal)", num(alvo[0] * 1e12)), etiqueta="calculado", fonte=alvo[2],
                               motivo=T("Cálculo com 5 pF de capacitância parasita das trilhas e dos pinos.") + ("" if v == OK else T(" A carga aplicada difere da especificada e desloca a frequência de oscilação.")),
                               conserto="" if v == OK else T("Utilizar capacitores de {0} pF.", num(max(2 * (alvo[0] - 5e-12), 0) * 1e12, 0)), **base)
                else:
                    yield Item("cristal", T("{0}: capacitores de carga", ref), NAO_AVALIADO, valor=val, limite="", etiqueta="calculado", fonte=T("5 pF de capacitância parasita considerados"),
                               motivo=T("A capacitância de carga (CL) especificada para o cristal não foi determinada."), conserto=T("Medir a frequência de oscilação com ponta de baixa capacitância."), **base)


def terminacao_can(ctx):
    for ref in ctx.cat.refs("can"):
        p = ctx.placa.pecas[ref]
        # CANL no pino 6 e CANH no 7 é o padrão dos transceptores de 8 pinos
        if len(p.pinos) != 8 or not p.pinos.get("6") or not p.pinos.get("7"):
            continue
        l, h = p.pinos["6"], p.pinos["7"]
        base = dict(redes=[h, l], x=p.x, y=p.y, lado=p.lado)
        achado = None
        for r in ctx.cat.refs("resistor"):
            v = ohms(ctx.placa.pecas[r].valor)
            if not v or not 100 <= v <= 130:
                continue
            ns = set(ctx.placa.pecas[r].pinos.values())
            if ns == {l, h}:
                achado = (r, None)
                break
            for lado, outro in ((l, h), (h, l)):
                resto = ns - {lado}
                if lado in ns and len(resto) == 1:
                    for sw, _ in ctx.cat.vizinhos(next(iter(resto)), "chave"):
                        if outro in ctx.placa.pecas[sw].pinos.values():
                            achado = (r, sw)
            if achado:
                break
        if achado:
            r, sw = achado
            yield Item("can", T("Terminação do {0}", ref), OK, pecas=[ref, r] + ([sw] if sw else []), valor=T("{0} de {1}", r, ctx.placa.pecas[r].valor) + (T(", selecionado pela chave {0}", sw) if sw else ""),
                       limite=T("120 Ω em cada extremidade do barramento"), fonte="ISO 11898-2",
                       motivo=(T("A terminação é selecionável e deve ser ativada somente quando a placa estiver em uma extremidade do barramento.") if sw else T("Terminação fixa: a placa deve ser instalada em uma extremidade do barramento.")), **base)
        else:
            yield Item("can", T("Terminação do {0}", ref), ATENCAO, pecas=[ref], valor=T("Resistor de terminação ausente"), limite=T("120 Ω em cada extremidade do barramento"), fonte="ISO 11898-2",
                       motivo=T("Sem terminação nas duas extremidades, as reflexões degradam o sinal e provocam erros de comunicação. A ausência é aceitável em nó intermediário do barramento."),
                       conserto=T("Prever resistor de 120 Ω entre CANH e CANL, selecionável por chave ou jumper."), **base)


def situacao(chave, veredito, dados):
    """(situação final, justificativa, ensaio, motivo novo, ação nova). None quando o ponto foi descartado na conferência."""
    c = dados.get("claude") or {}
    if "decisoes" not in c or veredito not in (FORA, ATENCAO, NAO_AVALIADO):
        return veredito, "", "", "", ""
    if chave in (dados.get("aceites") or {}):
        return ACEITO, T("{0} (aceite registrado pelo responsável)", maiuscula(dados['aceites'][chave])), "", "", ""
    if veredito == FORA:
        return CORRIGIR, "", "", "", ""
    d = c["decisoes"].get(chave)
    if not d:
        return AVALIANDO, "", "", "", ""
    if d["d"] == "descartar":
        return None
    return {"corrigir": (CORRIGIR, "", "", d["texto"], d["acao"]), "recomendacao": (RECOMENDACAO, "", "", d["texto"], d["acao"]), "aceito": (ACEITO, d["texto"], "", "", ""), "ensaio": (ENSAIO, "", d["acao"], d["texto"], "")}[d["d"]]


def situar(i, dados):
    s = situacao(i.chave, i.veredito, dados)
    if s is None:
        return None
    i.aceite = i.veredito != ACEITO and s[0] == ACEITO and i.chave in (dados.get("aceites") or {})
    i.veredito, i.justificativa, i.ensaio = s[:3]
    i.motivo, i.conserto = s[3] or i.motivo, s[4] or i.conserto
    return i


def checar(placa, geo, dados):
    ctx = Contexto(placa, geo, dados)
    itens = []
    for f in (desacoplamento, retorno, esd, largura, regulador, cristal, terminacao_can):
        itens += list(f(ctx))
    from .analise import itens as do_claude
    itens += list(do_claude(ctx))
    itens = [i for i in (situar(i, dados) for i in itens) if i]
    itens.sort(key=lambda i: (GRAVIDADE[i.veredito], not i.passa, list(GRUPOS).index(i.regra)))
    for n, i in enumerate(itens, 1):
        i.id = f"i{n}"
    return itens


def nome_tipo(t):
    return T(NOMES.get(t, t))
