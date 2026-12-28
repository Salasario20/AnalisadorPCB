"""Copia o occt-import-js para a tela, trocando os dois pontos que geram código em tempo de execução por funções comuns.
Assim a página continua proibindo 'eval'. Uso: leitor_step.py PASTA_COM_NODE_MODULES"""
import os
import shutil
import sys

de = os.path.join(sys.argv[1], "node_modules", "occt-import-js", "dist")
para = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "analisador", "web")
js = open(os.path.join(de, "occt-import-js.js"), encoding="utf-8").read()


def trocar(js, ini, fim, novo):
    assert js.count(ini) == 1, ini
    a = js.index(ini)
    b = js.index(fim, a) + len(fim)
    return js[:a] + novo + js[b:]


js = trocar(js, "let[args,invokerFnBody]=createJsInvoker(", "newFunc(Function,args)(...closureArgs);", """var invokerFn=function(...args){
if(args.length!==argCount-2)throwBindingError(`function ${humanName} called with ${args.length} arguments, expected ${argCount-2}`);
var destructors=needsDestructorStack?[]:null,wired=[],call=[cppTargetFunc],thisWired;
if(isClassMethodFunc){thisWired=argTypes[1]["toWireType"](destructors,this);call.push(thisWired)}
for(var i=0;i<argCount-2;++i){var w=argTypes[i+2]["toWireType"](destructors,args[i]);wired.push(w);call.push(w)}
var rv=cppInvokerFunc(...call);
if(needsDestructorStack)runDestructors(destructors);else for(var i=isClassMethodFunc?1:2;i<argTypes.length;i++)if(argTypes[i].destructorFunction!==null)argTypes[i].destructorFunction(i===1?thisWired:wired[i-2]);
if(returns)return argTypes[0]["fromWireType"](rv)};""")
js = trocar(js, "var functionBody=`return function (obj, func, destructorsRef, args) {", "newFunc(Function,params)(...args);", """var invokerFunction=(obj,func,destructorsRef,args)=>{
var offset=0,list=kind===0?[obj]:[];for(var i=0;i<argCount;++i){list.push(types[i]["readValueFromPointer"](args+offset));offset+=types[i].argPackAdvance}
var rv=kind===1?new func(...list):func.call(...list);if(!retType.isVoid)return emval_returnValue(retType,destructorsRef,rv)};""")
with open(os.path.join(para, "occt-import-js.js"), "w", encoding="utf-8") as f:
    f.write("/* occt-import-js 0.0.23 (LGPL-2.1), github.com/kovacsv/occt-import-js. Alterado por tools/leitor_step.py: sem geração de código. */\n" + js)
shutil.copy(os.path.join(de, "occt-import-js.wasm"), para)
with open(os.path.join(para, "occt-import-js.LICENCA.txt"), "w", encoding="utf-8") as f:
    for a in ("license.occt-import-js.txt", "license.occt.txt"):
        f.write(open(os.path.join(de, a), encoding="utf-8", errors="replace").read() + "\n\n")
