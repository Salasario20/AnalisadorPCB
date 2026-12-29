"""Placa aberta, valores digitados e tudo o que a tela pede. Não depende da janela."""
from __future__ import annotations

import copy
import datetime
import hashlib
import json
import math
import os
import sys
import tempfile
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from .idioma import T, de_novo, fonte as fonte_de, pt
from . import VERSAO, analise, esquema, ia, idioma, mapas
from .abrir import abrir_placa
from .checagens import ATENCAO, FORA, GRUPOS, NAO_AVALIADO, AVALIANDO, CORRIGIR, Contexto, capacidade, checar, amp, maiuscula, nome_tipo, num, origem, situacao
from .geometria import Geo
from .ipc2581 import ErroDeLeitura
from .pecas import datasheet_de, eh_gnd, sem_conexao
from .pendencias import listar

# campo -> (fator para a unidade interna, mínimo, máximo) no que a pessoa digita
CAMPOS = {
    "tensao": (1, -60, 400), "corrente": (1e-3, 0, 100000), "consumo": (1e-3, 0, 100000),
    "theta": (1, 0.1, 2000), "tjmax": (1, 40, 300), "imax": (1e-3, 1, 100000), "vinmax": (1, 0.5, 400),
    "cin": (1e-6, 0.001, 10000), "cout": (1e-6, 0.001, 10000), "cl": (1e-12, 1, 100),
}
UNIDADE = {"tensao": "V", "corrente": "mA", "consumo": "mA", "theta": "°C/W", "tjmax": "°C", "imax": "mA", "vinmax": "V", "cin": "µF", "cout": "µF", "cl": "pF"}
ROTULO = {"tensao": "Tensão", "corrente": "Corrente", "consumo": "Consumo", "theta": "Resistência térmica (θJA)", "tjmax": "Temperatura máxima da junção",
          "imax": "Corrente máxima", "vinmax": "Tensão máxima de entrada", "cin": "Capacitor mínimo na entrada", "cout": "Capacitor mínimo na saída", "cl": "Carga (CL)"}
CAMPOS_DO_TIPO = {"regulador": ["theta", "tjmax", "imax", "vinmax", "cin", "cout"], "cristal": ["cl"], "micro": ["consumo"], "can": ["consumo"], "ci": ["consumo"]}


class ErroDeValor(Exception):
    pass


class Cancelada(Exception):
    """A pessoa desistiu da análise no meio."""


# etapas da análise, na ordem em que aparecem na tela
ETAPAS = (("circuito", "Estudo do circuito e do consumo"), ("revisao", "Revisão das ligações"), ("datasheets", "Consulta aos datasheets"),
          ("mapas", "Cálculo dos mapas"), ("decisao", "Conclusão de cada ponto"))
MAX_DATASHEETS, JUNTOS = 6, 3


def pasta_dados():
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "AnalisadorPCB")


def ler_numero(texto, campo=None, nome="valor"):
    """'3,3' -> 3.3. Recusa texto e valores fora do razoável, com mensagem clara."""
    t = str(texto).strip().replace(" ", "")
    if "," in t and "." in t:
        t = t.replace(".", "") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
    t = t.replace(",", ".")
    try:
        v = float(t)
    except ValueError:
        raise ErroDeValor(T("{0}: \"{1}\" não é um número válido. Exemplo: 3,3.", nome, texto)) from None
    if not math.isfinite(v):
        raise ErroDeValor(T("{0}: informe um número válido.", nome))
    if campo:
        _, mi, ma = CAMPOS[campo]
        if not mi <= v <= ma:
            raise ErroDeValor(T("{0}: {1} {2} está fora da faixa admissível (de {3} a {4}).", nome, num(v, 3), UNIDADE[campo], num(mi, 3), num(ma)))
    return v


class Sessao:
    def __init__(self, pasta=None):
        self.pasta = pasta or pasta_dados()
        self.placa = self.geo = None
        self.dados = {}
        self.itens = []
        self.trava = threading.RLock()
        self._parou = threading.Event()
        self._arqs_esquema = []
        self.tmp = tempfile.TemporaryDirectory(prefix="analisador-abrir-", ignore_cleanup_errors=True)

    # ---------- abrir e guardar ----------
    def abrir(self, caminho, avisar=lambda t: None):
        caminho = os.path.abspath(os.fspath(caminho))
        avisar(T("Lendo o arquivo…"))
        placa = abrir_placa(caminho, self.tmp.name, avisar)
        avisar(T("Juntando o cobre de {0} redes…", len(placa.redes)))
        geo = Geo(placa)
        geo.cobre, geo.gnd      # noqa: B018 - já calcula aqui, fora da linha da janela
        with self.trava:
            self.placa, self.geo = placa, geo
            self.dados = self._carregar()
            self._da_biblioteca()
            avisar(T("Conferindo {0} peças…", sum(1 for p in placa.pecas.values() if p.pinos)))
            self.recalcular()
        self._recente(caminho)

    # ---------- biblioteca: o que já foi lido em datasheet vale para as próximas placas ----------
    def _biblioteca(self):
        try:
            with open(os.path.join(self.pasta, "biblioteca.json"), encoding="utf-8") as f:
                b = json.load(f)
            return b if isinstance(b, dict) else {}
        except (OSError, ValueError):
            return {}

    def _chave(self, ref):
        p = self.placa.pecas[ref]
        return f"{p.valor}|{p.encapsulamento}".lower() if p.valor else ""

    def _da_biblioteca(self):
        b = self._biblioteca()
        for ref in self.placa.pecas if b else ():
            for campo, d in b.get(self._chave(ref), {}).items():
                if campo in CAMPOS and isinstance(d, dict) and isinstance(d.get("v"), (int, float)):
                    self.dados["pecas"].setdefault(ref, {}).setdefault(campo, d)

    def _para_biblioteca(self, novos):
        b = self._biblioteca()
        for ref, campo, d in novos:
            if self._chave(ref):
                b.setdefault(self._chave(ref), {})[campo] = d
        self._gravar(os.path.join(self.pasta, "biblioteca.json"), b)

    def _arquivo_valores(self):
        chave = os.path.splitext(os.path.basename(self.placa.caminho))[0].lower()
        return os.path.join(self.pasta, "valores", hashlib.sha1(chave.encode()).hexdigest()[:16] + ".json")

    def _carregar(self):
        base = {"ambiente": 25.0, "redes": {}, "pecas": {}}
        try:
            with open(self._arquivo_valores(), encoding="utf-8") as f:
                lido = json.load(f)
            if isinstance(lido, dict):
                base.update({k: v for k, v in lido.items() if k in ("ambiente", "redes", "pecas", "cobre_um", "claude", "aceites", "relatorio", "esquema")})
        except (OSError, ValueError):
            pass
        return base

    @staticmethod
    def _gravar(arquivo, obj):
        os.makedirs(os.path.dirname(arquivo), exist_ok=True)
        tmp = arquivo + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
        os.replace(tmp, arquivo)

    def opcoes(self, **mudar):
        """O que vale para todas as placas: quem assina o relatório, o modelo do Claude e o ritmo medido das análises."""
        arq, op = os.path.join(self.pasta, "opcoes.json"), dict(responsavel="", empresa="", ritmos={}, video="opengl", video_escolhido=False, video_falhas=0, modelo="opus", idioma="", escala=1.0, esquema=True, divisoria=0.5, lateral=True)
        try:
            with open(arq, encoding="utf-8") as f:
                op.update({k: v for k, v in json.load(f).items() if k in op and type(v) is type(op[k])})
            op["escala"] = min(max(op["escala"], 0.6), 2.0)
        except (OSError, ValueError, AttributeError):
            pass
        if op["idioma"] not in idioma.IDIOMAS:
            op["idioma"] = idioma.do_sistema()
        if op["video"] not in ("opengl", "direto"):        # modo "compativel" das versões 0.7.1 e 0.7.2
            op["video"] = "opengl"
        if op["video"] == "direto" and not op["video_escolhido"]:       # até a 0.10.0, uma única abertura interrompida trocava o modo para sempre
            op["video"] = "opengl"
        if mudar:
            op.update({k: v for k, v in mudar.items() if k in op and type(v) is type(op[k])})
            try:
                self._gravar(arq, op)
            except OSError:
                pass
        return op

    def recentes(self):
        try:
            with open(os.path.join(self.pasta, "recentes.json"), encoding="utf-8") as f:
                return [c for c in json.load(f) if isinstance(c, str) and os.path.exists(c)][:6]
        except (OSError, ValueError, TypeError):
            return []

    def _recente(self, caminho):
        caminho = os.path.abspath(caminho)
        try:
            self._gravar(os.path.join(self.pasta, "recentes.json"), [caminho] + [c for c in self.recentes() if c != caminho][:5])
        except OSError:
            pass

    def mapa(self, nome):
        """Calor, loop, impedância ou queda. Fica guardado até algum valor mudar."""
        with self.trava:
            m, dados, placa, geo = self._mapas, copy.deepcopy(self.vista), self.placa, self.geo
        if nome not in m:
            m[nome] = mapas.fazer(nome, placa, geo, dados)
        r, cartoes = m[nome], []
        for c in r["cartoes"]:
            t = situacao(c["chave"], c["veredito"], dados)
            if t:
                cartoes.append(dict(c, veredito=t[0], justificativa=t[1] or t[2], texto=t[3] or c["texto"], conserto=t[4] or c["conserto"], original=c["veredito"]))
        return dict(r, cartoes=cartoes, comentario=((dados.get("claude") or {}).get("comentarios") or {}).get(nome, ""))

    # ---------- esquema ----------
    def esquema(self, caminho=""):
        """Esquema da placa aberta, já cruzado com ela. None quando não há arquivo. O caminho escolhido à mão fica guardado."""
        with self.trava:
            placa, guardado = self.placa, self.dados.get("esquema") or ""
        arq = caminho or (guardado if os.path.isfile(guardado) else "") or esquema.achar(placa.local or placa.caminho)
        if not arq:
            self._arqs_esquema = []
            return None
        e = esquema.ler_esquema(arq, placa)
        d = e.montar(placa)
        if d["estranho"] and (caminho or not guardado):
            raise ErroDeLeitura(T("O esquema {0} não corresponde a esta placa.", os.path.basename(arq)))
        with self.trava:
            if self.placa is not placa:
                raise ErroDeLeitura(T("A placa foi trocada durante a leitura do esquema."))
            self._arqs_esquema = e.arquivos
            if caminho:
                self.dados["esquema"] = os.path.abspath(caminho)
                try:
                    self._gravar(self._arquivo_valores(), self.dados)
                except OSError:
                    pass
        return d

    # ---------- idioma ----------
    @property
    def vista(self):
        """Os dados com os textos do Claude no idioma da tela. Para gravar, vale sempre `dados`."""
        c, i = self.dados.get("claude"), idioma.atual()
        if not c or c.get("idioma", "pt") == i:
            return self.dados
        return dict(self.dados, claude=analise.traduzida(c, (c.get("traducoes") or {}).get(i, {})))

    def _sem_traducao(self):
        c, i = self.dados.get("claude") or {}, idioma.atual()
        if not c or c.get("idioma", "pt") == i:
            return []
        ja = (c.get("traducoes") or {}).get(i, {})
        return [t for t in analise.textos(c) if t not in ja]

    def mudar_idioma(self, novo):
        """Troca o idioma da tela e do relatório. A análise e os aceites continuam valendo."""
        idioma.escolher(novo)
        self.opcoes(idioma=idioma.atual())
        if self.placa:
            with self.trava:
                self.recalcular()

    def traduzir(self):
        """Pede ao Claude só a tradução dos textos que ele já escreveu; nenhuma conclusão é refeita."""
        self._parou.clear()
        ia.escolher(self.opcoes()["modelo"])
        placa, i, falta = self.placa, idioma.atual(), self._sem_traducao()
        if not falta:
            return
        novas = analise.traduzir(falta, i)
        with self.trava:
            if self.placa is not placa:
                raise Cancelada
            c = self.dados.get("claude") or {}
            tr = dict(c.get("traducoes") or {})
            tr[i] = {**tr.get(i, {}), **novas}
            self.dados["claude"] = dict(c, traducoes=tr)
            self.recalcular()
        try:
            self._gravar(self._arquivo_valores(), self.dados)
        except OSError:
            pass

    def recalcular(self, mapas=True):
        if mapas:
            self._mapas = {}
        self.itens = checar(self.placa, self.geo, self.vista)

    # ---------- valores ----------
    def salvar(self, mudancas):
        """[{grupo, alvo, campo, texto, origem?, fonte?}]; texto vazio apaga. Tudo ou nada."""
        novo, lidos = copy.deepcopy(self.dados), []
        for m in mudancas:
            grupo, alvo, campo, texto = m.get("grupo"), m.get("alvo"), m.get("campo"), str(m.get("texto", "")).strip()
            if grupo == "aceite":
                item = next((i for i in self.itens if i.id == alvo), None)
                if not item:
                    raise ErroDeValor(T("O item não existe mais. Abra a lista novamente."))
                if not texto:
                    novo.setdefault("aceites", {}).pop(item.chave, None)
                elif len(texto) < 15:
                    raise ErroDeValor(T("Escreva a justificativa técnica do aceite."))
                else:
                    novo.setdefault("aceites", {})[item.chave] = texto[:600]
                continue
            if grupo == "placa":
                if campo == "ambiente":
                    v = ler_numero(texto or "25", nome=T("Temperatura ambiente"))
                    if not -40 <= v <= 100:
                        raise ErroDeValor(T("Temperatura ambiente: informe um valor de -40 a 100 °C."))
                    novo["ambiente"] = v
                elif campo == "cobre_um":
                    v = ler_numero(texto, nome=T("Cobre"))
                    if not 5 <= v <= 400:
                        raise ErroDeValor(T("Cobre: informe um valor de 5 a 400 µm (1 oz = 35 µm)."))
                    novo["cobre_um"] = v
                continue
            if campo not in CAMPOS or grupo not in ("rede", "peca"):
                raise ErroDeValor(T("Campo desconhecido."))
            if grupo == "peca" and alvo not in self.placa.pecas or grupo == "rede" and alvo not in self.placa.redes:
                raise ErroDeValor(T("{0} não existe nesta placa.", alvo))
            tabela = novo["redes" if grupo == "rede" else "pecas"].setdefault(alvo, {})
            if not texto:
                tabela.pop(campo, None)
                continue
            v = ler_numero(texto, campo, T("{0} de {1}", T(ROTULO[campo]), alvo))
            origem = m.get("origem") if m.get("origem") in ("digitado", "do datasheet", "lido pelo Claude") else "digitado"
            tabela[campo] = {"v": v * CAMPOS[campo][0], "origem": origem, "fonte": str(m.get("fonte") or "")[:300]}
            if grupo == "peca" and origem != "digitado":
                lidos.append((alvo, campo, tabela[campo]))
        self.dados = novo
        self.recalcular()
        try:
            self._gravar(self._arquivo_valores(), novo)
            if lidos:
                self._para_biblioteca(lidos)
        except OSError:
            return T("Os valores foram aplicados, mas não puderam ser gravados para a próxima abertura.")
        return ""

    # ---------- respostas para a tela ----------
    def _painel(self):
        n = sum("#" in r for r in self.placa.pecas)
        return [T("Este arquivo parece um painel com várias cópias da placa. Para um relatório menor e a temperatura correta de cada unidade, abra o arquivo da placa individual.")] if n > 10 and n >= 0.45 * len(self.placa.pecas) else []

    def resumo(self):
        p = self.placa
        iso = [c for c in p.camadas if c.tipo == "isolante"]
        ctx = Contexto(p, self.geo, self.vista)
        cont = {}
        for i in self.itens:
            cont[i.veredito] = cont.get(i.veredito, 0) + 1
        xs, ys = [a for a, _ in p.contorno], [b for _, b in p.contorno]
        return dict(
            versao=VERSAO, caminho=p.caminho, nome=p.nome, arquivo=os.path.basename(p.caminho), avisos=[de_novo(a) for a in p.avisos] + self._painel(),
            largura=max(xs) - min(xs), altura=max(ys) - min(ys), espessura=p.espessura,
            camadas=len(p.cobres), material=iso[0].material if iso else "", er=iso[0].er if iso else None,
            cobre_um=ctx.cobre_mm(p.cobres[0].nome) * 1000 if p.cobres else 35,
            pecas=sum(1 for r in p.pecas if ctx.cat.tipo[r] != "mecanica"), redes=len(p.redes),
            correntes=self.correntes(ctx), ambiente=self.dados["ambiente"], contagem=cont, grupos={k: T(v) for k, v in GRUPOS.items()},
            itens=[i.json() for i in self.itens], claude=self.claude(), relatorio=self.dados.get("relatorio") or {},
        )

    # ---------- análise do Claude ----------
    def claude(self):
        """Situação da análise para a tela. Só com `pronta` o resultado aparece."""
        c = self.vista.get("claude") or {}
        velha = bool(c) and c.get("placa") != analise.assinatura(self.placa)
        antiga = bool(c) and c.get("formato") != analise.FORMATO       # feita por versão anterior do programa: refaz
        return dict(pronta="decisoes" in c and not velha and not antiga, velha=velha, resumo=c.get("resumo", ""), bons=c.get("bons", []), premissas=c.get("premissas", []), quando=idioma.data(c.get("quando", "")), traduzir=len(self._sem_traducao()), modelos=c.get("modelos", []),
                    avaliando=sum(i.veredito == AVALIANDO for i in self.itens), corrigir=sum(i.veredito == CORRIGIR for i in self.itens))

    def _guardar_claude(self, placa, partes):
        """Junta uma parte da análise e recalcula. A placa pode ter sido salva de novo no meio; se o circuito mudou, a análise para."""
        with self.trava:
            if self.placa is not placa and analise.assinatura(self.placa) != analise.assinatura(placa):
                raise Cancelada
            c = self.dados.get("claude") or {}
            self.dados["claude"] = dict(c, **partes, modelos=list(dict.fromkeys([*c.get("modelos", []), *ia.usados()])))
            self.recalcular()
            try:
                self._gravar(self._arquivo_valores(), self.dados)
            except OSError:
                pass

    def refazer(self):
        """Esquece a análise guardada, para fazer de novo com o modelo escolhido. Os aceites do responsável ficam."""
        with self.trava:
            self.dados.pop("claude", None)
            self.recalcular()

    def cancelar(self):
        self._parou.set()
        ia.parar()

    def _faltam_datasheets(self):
        """[(peça, [campos])]: primeiro os reguladores, que definem o calor, depois quem mais consome."""
        c, peso, campos = self.dados.get("claude") or {}, {}, {}
        for p in listar(self.placa, self.geo, self.dados):
            if p["ia"] and p["alvo"] not in c.get("sem_datasheet", []):
                peso[p["alvo"]] = max(peso.get(p["alvo"], 0), (p["estimado"] or 0.5) if p["campo"] == "consumo" else 1e3)
                campos.setdefault(p["alvo"], []).append(p["campo"])
        # peças iguais usam o mesmo datasheet: basta uma
        vistas, saida = set(), []
        for ref in sorted(peso, key=lambda r: -peso[r]):
            k = (self.codigo(ref).lower(), self.placa.pecas[ref].encapsulamento)
            if k not in vistas and (peso[ref] >= 0.005 or not c):
                vistas.add(k)
                saida.append((ref, campos[ref]))
        return saida[:MAX_DATASHEETS]

    def _ritmo(self):
        """Quanto este computador leva em relação ao previsto, com o modelo escolhido. Cada modelo tem a própria velocidade."""
        op = self.opcoes()
        k = op["ritmos"].get(op["modelo"])
        return k if isinstance(k, (int, float)) and 0.1 < k < 10 else {"opus": 1.2, "sonnet": 0.9, "fable": 1.6}.get(op["modelo"], 1.2)

    def _prever(self):
        """{etapa: segundos}. Cresce com a placa e é ajustado pelo tempo que as análises anteriores levaram neste computador."""
        n, k = sum(1 for p in self.placa.pecas.values() if p.pinos), self._ritmo()
        ds = len(self._faltam_datasheets())
        pontos = sum(i.veredito in (ATENCAO, NAO_AVALIADO, AVALIANDO) for i in self.itens)
        t = dict(circuito=min(45 + 0.35 * n, 300), revisao=min(70 + 0.5 * n, 420), datasheets=70 * math.ceil(ds / JUNTOS), decisao=50 + 2.5 * min(pontos + 2, 150))
        return dict({e: v * k for e, v in t.items()}, mapas=min(4 + len(self.placa.trilhas) / 1200, 45))

    def analisar(self, avisar=lambda d: None):
        """A análise inteira. Continua de onde parou se uma etapa anterior já está guardada."""
        self._parou.clear()
        ia.escolher(self.opcoes()["modelo"])
        ia.usados()
        placa, ini = self.placa, time.monotonic()
        c = self.dados.get("claude") or {}
        if c.get("formato") == 2 and c.get("placa") == analise.assinatura(placa):
            # o formato 3 só mudou a conclusão dos pontos: o circuito e a revisão guardados continuam valendo
            with self.trava:
                self.dados["claude"] = c = dict({k: v for k, v in c.items() if k not in ("decisoes", "comentarios")}, formato=analise.FORMATO)
                self.recalcular()
        if c and (c.get("placa") != analise.assinatura(placa) or c.get("formato") != analise.FORMATO):
            c = {}
            with self.trava:
                self.dados.pop("claude", None)
                self.recalcular()
        estado = {e: "espera" for e, _ in ETAPAS}
        if c.get("resumo"):
            estado["circuito"] = "feito"
        if "achados" in c:
            estado["revisao"] = estado["datasheets"] = "feito"
        prev, inicio, notas, usado = self._prever(), {}, [], {}

        def mostrar(etapa=None, novo=None, nota=""):
            if self._parou.is_set():
                raise Cancelada
            if etapa:
                estado[etapa] = novo
                if novo == "fazendo":
                    inicio[etapa] = time.monotonic()
                elif etapa in inicio:
                    usado[etapa] = time.monotonic() - inicio[etapa]
            if nota:
                notas.append(nota)
            falta = {e: 0 if estado[e] == "feito" else max(prev[e] - (time.monotonic() - inicio[e] if e in inicio else 0), 3) for e in prev}
            avisar(dict(etapas=[dict(id=e, nome=T(n), estado=estado[e]) for e, n in ETAPAS], resta=round(falta["circuito"] + max(falta["revisao"], falta["datasheets"]) + falta["mapas"] + falta["decisao"]),
                        notas=notas[-6:], resumo=(self.vista.get("claude") or {}).get("resumo", "")))

        try:
            if estado["circuito"] != "feito":
                mostrar("circuito", "fazendo")
                novo = analise.consumo(placa, self.geo, copy.deepcopy(self.dados))
                self._guardar_claude(placa, dict(novo, formato=analise.FORMATO, placa=analise.assinatura(placa), idioma=idioma.atual(), quando=datetime.datetime.now().strftime("%d/%m/%Y")))
                prev.update({k: v for k, v in self._prever().items() if k in ("datasheets", "decisao")})
                mostrar("circuito", "feito", T("Circuito identificado: {0} componentes ativos", len(novo['pecas'])))
            if estado["revisao"] != "feito":
                self._revisar_e_ler(placa, mostrar)
            mostrar("mapas", "fazendo")
            for nome in mapas.NOMES:
                self.mapa(nome)
                mostrar()
            mostrar("mapas", "feito", T("Mapas térmico, de laços, de impedância e de queda de tensão calculados"))
            mostrar("decisao", "fazendo")
            self._concluir(placa)
            mostrar("decisao", "feito")
        except ia.ErroIA:
            if self._parou.is_set():
                raise Cancelada from None
            raise
        # o ritmo se ajusta aos poucos: uma análise fora da curva não estraga a previsão seguinte
        com = [e for e in ("circuito", "revisao", "decisao") if e in usado]
        if com:
            k = self._ritmo()
            real = sum(usado[e] for e in com) / sum(prev[e] / k for e in com)
            op = self.opcoes()
            self.opcoes(ritmos={**op["ritmos"], op["modelo"]: round(min(max(0.5 * k + 0.5 * real, 0.2), 6.0), 3)})
        print(f"[análise] {time.monotonic() - ini:.0f} s: " + ", ".join(f"{e} {v:.0f}/{prev[e]:.0f}" for e, v in usado.items()), file=sys.stderr)

    def _revisar_e_ler(self, placa, mostrar):
        """Revisão das ligações e datasheets ao mesmo tempo. Datasheet demorado não segura a análise: fica a estimativa de projeto."""
        dados = copy.deepcopy(self.dados)
        feito = "\n".join(f"[{i.veredito}] {i.titulo}: {i.valor}. {i.motivo}" for i in self.itens if i.regra != "claude" and i.veredito in (FORA, ATENCAO, NAO_AVALIADO))
        ler, sem = self._faltam_datasheets(), []
        mostrar("revisao", "fazendo")
        mostrar("datasheets", "fazendo" if ler else "feito")
        with ThreadPoolExecutor(JUNTOS + 1) as ex:
            rev = ex.submit(analise.revisao, placa, self.geo, dados, feito)
            fila = {ex.submit(self._ler_datasheet, placa, ref, campos): ref for ref, campos in ler}
            try:
                fim, revista = None, False
                while fila or not revista:
                    prontos, _ = wait([*fila, *([] if revista else [rev])], timeout=1, return_when=FIRST_COMPLETED)
                    for f in prontos:
                        if f is rev:
                            rev.result()
                            revista = True
                            mostrar("revisao", "feito", T("Ligações revisadas"))
                            continue
                        ref = fila.pop(f)
                        n = f.result()
                        if n:
                            mostrar(nota=T("Datasheet do {0} conferido. Parâmetros aplicados: {1}", ref, n))
                        else:
                            sem.append(ref)
                    if self._parou.is_set():
                        raise Cancelada
                    if revista and fila:
                        fim = fim or time.monotonic() + 75
                        if time.monotonic() > fim:
                            for f in fila:
                                f.cancel()
                            ia.parar("datasheet")
                            sem += list(fila.values())
                            break
            except BaseException:
                for f in fila:
                    f.cancel()
                ia.parar()
                raise
        mostrar("datasheets", "feito")
        self._guardar_claude(placa, dict(rev.result(), sem_datasheet=sem))

    def _ler_datasheet(self, placa, ref, campos):
        """Quantos valores entraram. Só entra o que foi conferido no próprio PDF do fabricante."""
        try:
            sug = ia.ler_datasheet(self.codigo(ref), placa.pecas[ref].encapsulamento, campos, limite=240)
        except ia.ErroIA as e:
            print(f"[datasheet] {ref}: {e}", file=sys.stderr)
            if "limite de uso" in pt(e.args[0]):
                raise
            return 0
        n = 0
        with self.trava:
            iguais = [r for r in self.placa.pecas if self.placa.pecas[r].valor == placa.pecas[ref].valor and self.placa.pecas[r].encapsulamento == placa.pecas[ref].encapsulamento]
            for c in sug:
                if c["conferido"] and iguais:
                    try:
                        self.salvar([dict(grupo="peca", alvo=r, campo=c["campo"], texto=repr(c["valor"]), origem="lido pelo Claude", fonte=c["fonte"]) for r in iguais])
                        n += 1
                    except ErroDeValor:
                        pass
        return n

    def _pontos(self):
        """O que ainda não tem conclusão, das regras e dos mapas."""
        c = self.dados.get("claude") or {}
        ja, aceites, aberto = c.get("decisoes", {}), self.dados.get("aceites") or {}, (ATENCAO, NAO_AVALIADO, AVALIANDO)
        p = [dict(chave=i.chave, grupo=T(GRUPOS[i.regra]), titulo=i.titulo, valor=i.valor, limite=i.limite, motivo=i.motivo, conserto=i.conserto, revisao=i.regra == "claude", passa=i.passa) for i in self.itens if i.veredito in aberto]
        for nome in mapas.NOMES:
            p += [dict(chave=m["chave"], grupo=T(mapas.NOMES[nome]), titulo=m["titulo"], valor=m["valor"], limite="", motivo=m["texto"], conserto=m["conserto"], revisao=False, passa=False) for m in self.mapa(nome)["cartoes"] if m["veredito"] in aberto]
        return [x for x in p if x["chave"] not in ja and x["chave"] not in aceites]

    def _concluir(self, placa):
        texto = "\n\n".join(f"{m['nome'].upper()}: {m['resumo']}\n" + "\n".join(f"- {c['titulo']}: {c['valor']}" for c in m["cartoes"][:12]) for m in map(self.mapa, mapas.NOMES))
        novas, coment = analise.decidir(placa, self.geo, copy.deepcopy(self.dados), self._pontos(), texto)
        with self.trava:
            c = self.dados.get("claude") or {}
            guarda = self._mapas
            self._guardar_claude(placa, dict(decisoes={**c.get("decisoes", {}), **novas}, comentarios=coment or c.get("comentarios", {})))
            if self.placa is placa:
                self._mapas = guarda        # as decisões não mudam as contas

    def reavaliar(self):
        """Depois que a pessoa mexe no desenho e salva: conclui só os pontos que mudaram."""
        self._parou.clear()
        ia.escolher(self.opcoes()["modelo"])
        self._concluir(self.placa)

    def relatorio_dados(self, responsavel="", empresa="", revisao="", projeto=""):
        self.opcoes(responsavel=str(responsavel)[:80], empresa=str(empresa)[:80])
        with self.trava:
            self.dados["relatorio"] = dict(revisao=str(revisao)[:30], projeto=str(projeto)[:80])
            try:
                self._gravar(self._arquivo_valores(), self.dados)
            except OSError:
                pass

    def codigo(self, ref):
        """Código para procurar o datasheet: o que o Claude reconheceu vale quando o valor é um código interno."""
        p = self.placa.pecas[ref]
        return ((self.dados.get("claude") or {}).get("pecas", {}).get(ref, {}).get("codigo") or p.valor)

    def correntes(self, ctx=None):
        """Quanto cada rede de alimentação puxa, com a conta aberta."""
        ctx = ctx or Contexto(self.placa, self.geo, self.dados)
        saida = []
        for rede in sorted(ctx.cat.alimentacao):
            linhas, faltam = ctx.consumos(rede)
            dig = self.dados["redes"].get(rede, {}).get("corrente")
            # o lado de lá do fusível é a mesma corrente: não repete
            if not linhas and not dig or rede in ctx.cat.origem_alim and not dig:
                continue
            saida.append(dict(rede=rede, claude=not dig and any(x.get("claude") for x in linhas), digitado=bool(dig), total=amp(dig["v"] if dig else sum(x["a"] for x in linhas)), faltam=faltam, externas=ctx.cargas_externas(rede),
                              linhas=[dict(ref=x["ref"], valor=T("{0} mA", num(x['a'] * 1000)), texto=maiuscula(x["texto"]), fonte=maiuscula(x["fonte"])) for x in sorted(linhas, key=lambda x: -x["a"])]))
        return saida

    def _campo(self, ctx, grupo, alvo, campo):
        d = self.dados["redes" if grupo == "rede" else "pecas"].get(alvo, {}).get(campo)
        f = CAMPOS[campo][0]
        saida = dict(grupo=grupo, alvo=alvo, campo=campo, rotulo=T(ROTULO[campo]), unidade=UNIDADE[campo], texto="", etiqueta="", fonte="", padrao="")
        if d:
            saida.update(texto=num(d["v"] / f, 3), etiqueta=d.get("origem", "digitado"), fonte=fonte_de(d.get("fonte")) or T("informado pelo usuário"))
        elif grupo == "peca":
            v = ctx.dado_peca(alvo, campo)
            q = max(ctx.claude.get("consumos", {}).get(alvo, {}).values(), key=lambda x: x["a"], default=None) if campo == "consumo" and not v else None
            if v:
                saida.update(padrao=num(v[0] / f, 3), etiqueta=v[1], fonte=v[2])
            elif q:
                saida.update(padrao=num(q["a"] * 1000, 3), etiqueta=analise.ORIGEM, fonte=q["motivo"])
        elif campo == "tensao" and ctx.cat.alimentacao.get(alvo) is not None:
            saida.update(padrao=num(ctx.cat.alimentacao[alvo], 2), etiqueta="suposto", fonte=T("Tensão nominal indicada no nome da rede"))
        elif campo == "tensao" and ctx.tensao(alvo):
            saida.update(padrao=num(ctx.tensao(alvo)[0], 2), etiqueta=ctx.tensao(alvo)[1], fonte=ctx.claude["redes"][alvo]["motivo"])
        saida.update(etiqueta=origem(saida["etiqueta"]), fonte=maiuscula(saida["fonte"]))
        return saida

    def peca(self, ref):
        p = self.placa.pecas[ref]
        ctx = Contexto(self.placa, self.geo, self.vista)
        t = ctx.cat.tipo[ref]
        ds = datasheet_de(p.valor)
        pinos = sorted(p.pinos.items(), key=lambda kv: (len(kv[0]), kv[0]))
        return dict(
            funcao=ctx.claude.get("pecas", {}).get(ref, {}).get("funcao", ""),
            classe="peca", ref=ref, titulo=f"{ref} · {p.valor}" if p.valor else ref, tipo=nome_tipo(t), encapsulamento=p.encapsulamento, lado=p.lado,
            pinos=[(a, "" if sem_conexao(b) else b) for a, b in pinos],
            campos=[self._campo(ctx, "peca", ref, c) for c in CAMPOS_DO_TIPO.get(t, [])],
            datasheet=ds["url"] if ds else "", itens=[i.id for i in self.itens if i.pecas and ref in i.pecas], pode_ia=t in CAMPOS_DO_TIPO and t != "cristal",
        )

    def rede(self, rede):
        ctx = Contexto(self.placa, self.geo, self.vista)
        g = self.geo
        larg = g.larguras(rede)
        cams = sorted({c for (c, r), a in g.cobre.items() if r == rede and not a.is_empty})
        linhas = [(T("Comprimento total"), T("{0} mm", num(g.comprimento(rede)))), (T("Camadas"), ", ".join(cams))]
        if larg:
            linhas.append((T("Larguras"), ", ".join(num(x, 2) for x in larg) + " mm"))
            cam = next((t.camada for t in self.placa.trilhas_de(rede) if round(t.largura, 3) == larg[0]), cams[0])
            linhas.append((T("Capacidade da mais estreita"), T("{0} para elevação de 10 °C (IPC-2221)", amp(capacidade(larg[0], ctx.cobre_mm(cam), 10, ctx.interna(cam))))))
        if self.placa.malhas_da(rede):
            linhas.append((T("Plano de cobre"), T("Sim")))
        ligadas = sorted({r for r, _ in ctx.cat.na_rede.get(rede, [])})
        alim = rede in ctx.cat.alimentacao
        papel = "GND" if eh_gnd(rede) else T("Alimentação") if alim else T("Sinal")
        return dict(classe="rede", ref=rede, titulo=T("Rede {0}", rede), tipo=papel, linhas=linhas, ligadas=ligadas, corrente=next((c for c in self.correntes(ctx) if c["rede"] == rede), None),
                    campos=[self._campo(ctx, "rede", rede, c) for c in ("tensao", "corrente")] if alim else [],
                    itens=[i.id for i in self.itens if rede in i.redes and i.regra != "desacoplamento" or rede in i.redes and alim])

    def contexto_ia(self):
        """Resumo em texto que vai para o Claude. Nunca o arquivo inteiro."""
        r = self.resumo()
        linhas = [f"Placa {r['nome']}: {num(r['largura'])} x {num(r['altura'])} mm, {r['camadas']} camadas, {num(r['espessura'], 2)} mm, cobre {num(r['cobre_um'], 0)} µm, ambiente {num(r['ambiente'])} °C.", "", "PEÇAS:"]
        for ref, p in self.placa.pecas.items():
            if p.pinos:
                linhas.append(f"{ref} | {p.valor} | {p.encapsulamento} | " + ", ".join(f"{a}={b}" for a, b in list(p.pinos.items())[:80] if not sem_conexao(b)))
        c = self.dados.get("claude") or {}
        if c.get("resumo"):
            linhas += ["", "DESCRICAO DO CIRCUITO:", c["resumo"]]
        linhas += ["", "RESULTADOS:"]
        for i in self.itens:
            linhas.append(f"[{i.veredito}] {GRUPOS[i.regra]} | {i.titulo} | valor: {i.valor} | limite: {i.limite} | origem: {i.etiqueta} | fonte: {i.fonte} | motivo: {i.motivo} | ação: {i.conserto or i.ensaio} | justificativa: {i.justificativa}")
        linhas += ["", "CORRENTE ESTIMADA POR REDE (máximos somados):"]
        for c in r["correntes"]:
            linhas.append(f"{c['rede']}: até {c['total']} = " + "; ".join(f"{x['ref']} {x['valor']} ({x['texto']}; {x['fonte']})" for x in c["linhas"]) + (f" | FALTA: {', '.join(c['faltam'])}" if c["faltam"] else ""))
        for m in self._mapas.values():
            linhas += ["", f"{m['titulo'].upper()} ({m['nota']})", m["resumo"]] + [f"{c['titulo']}: {c['valor']}" for c in m["cartoes"][:25]]
        return "\n".join(linhas)[:60000]

    def nao_avaliados(self):
        return [i for i in self.itens if i.veredito == NAO_AVALIADO]


__all__ = ["Sessao", "ErroDeLeitura", "ErroDeValor", "pasta_dados"]
