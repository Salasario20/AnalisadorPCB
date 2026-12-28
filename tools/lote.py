"""Roda o programa inteiro numa placa, com respostas simuladas do Claude, e grava tempos, resultados e erro em JSON.

    python tools/lote.py placa.kicad_pcb saida.json

Para várias placas: ls placas/* | xargs -P2 -I{} sh -c 'python tools/lote.py "{}" "res/$(basename "{}").json"'
"""
import os,sys,tempfile,time,json,re,traceback,hashlib,resource
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
arq,saida=sys.argv[1:3]; R=dict(arq=arq,fase='abrir'); T=time.time()
def marca(f):
    global T; R[f]=round(time.time()-T,1); T=time.time(); grava()
def grava(): R['mem']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1024; json.dump(R,open(saida,'w'),ensure_ascii=False,default=str)
try:
    from analisador.sessao import Sessao
    from analisador.relatorio import gerar
    from analisador import analise,ia,mapas
    h=hashlib.sha1(open(arq,'rb').read()).hexdigest()
    s=Sessao(tempfile.mkdtemp()); s.abrir(arq); marca('t_abrir')
    p=s.placa; R['pecas']=len(p.pecas); R['camadas']=len(getattr(p,'cobre',[]) or [])
    R['itens']=[(i.regra,i.veredito,str(i.titulo),str(i.valor),str(i.limite)) for i in s.itens]
    R['correntes']=[str({k:v for k,v in c.items() if k!='linhas'})[:200] for c in s.correntes()]
    R['fase']='mapas'; R['mapas']={}
    for n in mapas.NOMES:
        R['fase']='mapa '+n; m=s.mapa(n); marca('t_'+n); R['mapas'][n]=dict(texto=str(m.get('resumo') or m.get('texto') or '')[:200],cartoes=[(str(c['titulo']),c['veredito'],str(c['valor'])) for c in m['cartoes']])
    R['fase']='analise'
    def f(t,web=False,limite=0,forte=False,grupo=""):
        R['maior']=max(R.get('maior',0),len(t))
        if "consumo MAXIMO" in t: return json.dumps(dict(resumo="Interface."))
        if "engenheiro senior" in t: return json.dumps(dict(achados=[],bons=[]))
        return json.dumps(dict(pontos=[dict(n=int(n),decisao="aceito",texto="O sinal opera em baixa frequência e com corrente inferior a 1 mA.") for n in re.findall(r"^(\d+)\. ",t.split("<pontos>")[1],re.M)],comentarios={}))
    analise.chamar=f
    def sem(*a,**k): raise ia.ErroIA("x")
    ia.ler_datasheet=sem
    s.analisar(); R['pronta']=s.claude()['pronta']; marca('t_analise')
    R['fase']='pdf'; gerar(s,saida.replace('.json','.pdf')); marca('t_pdf')
    from pypdf import PdfReader
    pg=PdfReader(saida.replace('.json','.pdf')).pages; R['paginas']=len(pg); t=' '.join(x.extract_text() for x in pg); R['nan']=re.findall(r'.{0,20}\b(?:nan|inf|None)\b.{0,10}',t)[:3]
    R['intacto']=h==hashlib.sha1(open(arq,'rb').read()).hexdigest(); R['fase']='ok'
except BaseException as e:
    R['erro']=f'{type(e).__name__}: {e}'[:300]; R['tb']=traceback.format_exc()[-1500:]
grava()
