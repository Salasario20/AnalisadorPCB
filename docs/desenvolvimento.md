# Desenvolvimento

[Índice](README.md)

## Preparar

Precisa do Python 3.10 ou mais novo e do [Rust](https://rustup.rs).

```bash
pip install -r requirements-dev.txt
python tools/compilar_nucleo.py       # uma vez, e sempre que nativo/ mudar
python main.py                        # abre
python main.py placa.kicad_pcb        # abre com a placa
python main.py --autoteste            # confere a instalação e sai
python -m pytest testes
```

No Windows, o Rust pede as ferramentas de compilação C++ da Microsoft. O instalador do Rust oferece a opção.

O que está no Git é suficiente para rodar. Ficam de fora a biblioteca compilada (`nucleo.dll` ou `libnucleo.so`) e a de modelos 3D (`pecas3d.zip`).

## Testes

81 testes em `testes/test_tudo.py`, sem abrir janela e sem chamar o Claude. O GitHub roda todos em Linux e Windows a cada envio (`.github/workflows/testes.yml`).

| Grupo | O que confere |
|---|---|
| Leitura | O KiCad lido direto dá o mesmo resultado que o IPC-2581 exportado pelo KiCad; arquivos defeituosos explicam o motivo |
| Física | IPC-2221, lei de Ohm em qualquer inclinação, conservação de energia, impedância contra campo resolvido numericamente |
| Regras | Boa prática nunca vira limite de norma; todo item tem explicação |
| Análise | Resposta ruim do Claude não quebra nem limpa o relatório; interrupção e retomada |
| Segurança | A placa nunca é alterada; a IA roda sem ferramentas; download só de endereço público |
| Idiomas | Nada sem tradução; trocar o idioma não muda decisões |

### Muitas placas de uma vez

```bash
python tools/lote.py placa.kicad_pcb saida.json
```

Roda o programa inteiro com respostas simuladas e grava tempos, memória, resultados e erro. Os números já obtidos estão em [Placas públicas testadas](placas-publicas.md).

## Ferramentas

| Arquivo | Função |
|---|---|
| `tools/compilar_nucleo.py` | Compila o Rust para este computador |
| `tools/nativo.sh` | Compila `.so` e `.dll` no Linux, para o instalador |
| `tools/tela.sh` | Gera `web/app.js` a partir de `web/fonte/` |
| `tools/textos.py` | Lista textos sem tradução |
| `tools/manual.py` | Gera os três manuais em PDF |
| `tools/prints.py` | Tira os prints desta documentação e gera o PDF de exemplo |
| `tools/conferir_links.py` | Confere os links e as imagens da documentação |
| `tools/lote.py` | Testa uma placa do começo ao fim |
| `tools/instalador.sh` | Monta o instalador |
| `tools/enxugar.py` | Tira do Python do instalador o que não é usado |
| `tools/converter_pecas.mjs`, `leitor_step.py`, `juntar_pecas.py` | Geram a biblioteca de modelos 3D |

### Mexer na tela

O código fica em `analisador/web/fonte/`. O `web/app.js` é gerado: não edite direto.

```bash
mkdir ../node && cd ../node && npm i three esbuild && cd -
tools/tela.sh ../node
```

### Refazer os prints

```bash
python tools/prints.py
```

Abre o programa de verdade com a placa de exemplo. Em computador sem tela, use `xvfb-run`. A conversão do PDF em imagem usa o `pdftoppm`, do Poppler.

## Acrescentar

### Uma verificação

1. Uma função em `checagens.py` que recebe o `Contexto` e devolve `Item`.
2. O nome em `GRUPOS` e a chamada em `checar`.
3. O limite em `REGRAS`, se for boa prática.
4. Textos com `T(...)` e as traduções ([como fazer](traducoes.md)).
5. Um teste com uma placa que passa e outra que não passa.

```python
yield Item("minha_regra", T("Rede {0}", rede), OK if bom else ATENCAO,
           valor=T("{0} mm", num(d)), limite=T("Até {0} mm", num(lim)), fonte=T(PRATICA),
           motivo=T("..."), conserto=T("..."), redes=[rede], x=x, y=y)
```

A regra devolve `OK`, `ATENCAO`, `FORA` ou `NAO_AVALIADO`. A situação que a pessoa vê sai depois, em `situacao`. **`FORA` é reservado a norma ou datasheet com valor confirmado.**

### Um componente conhecido

Uma entrada em `DATASHEETS`, em `pecas.py`, **sempre com seção e página lidas no documento**:

```python
{"casa": re.compile(r"^TLV755\d\d?P?DBV", re.I),
 "nome": "TLV755P em SOT-23-5 (DBV)",
 "url": "https://www.ti.com/lit/ds/symlink/tlv755p.pdf",
 "theta": (231.1, "datasheet TLV755P, seção 5.4, pág. 5 (placa padrão JEDEC)")}
```

O consumo entra pelo máximo: `consumo` para o componente inteiro ou `consumo_pino` por pino.

### Um formato

Veja [Leitores de arquivo](formatos.md#acrescentar-um-formato).

## Estilo

- Nomes e comentários em português.
- Texto de tela e de relatório em linguagem técnica e impessoal, com inicial maiúscula. Um teste confere.
- Comentário explica o motivo, não repete o código.
- Conta pesada vai para o Rust. O Python cuida de regra, texto e ordem das etapas.

## Gerar o instalador

No Linux, com `makensis`, `gcc-mingw-w64-x86-64` e o alvo `x86_64-pc-windows-gnu` do Rust:

```bash
tools/tela.sh PASTA_COM_NODE_MODULES
python tools/enxugar.py RUNTIME_CHEIO RUNTIME_FINAL
tools/nativo.sh
tools/instalador.sh RUNTIME_FINAL SAIDA
```

`RUNTIME_CHEIO` é o [python-build-standalone](https://github.com/astral-sh/python-build-standalone) 3.12 para Windows, com as bibliotecas `win_amd64` descompactadas em `Lib/site-packages`. O `pecas3d.zip` precisa estar em `analisador/`.

### Lista antes de publicar

1. `VERSAO` em `analisador/__init__.py`, nos três `docs/manual*.html` e nos README.
2. `CHANGELOG.md`.
3. `python tools/textos.py` sem pendência.
4. Testes e autoteste.
5. `python tools/prints.py` e `python tools/manual.py`, se a tela mudou.
6. Instalador testado em um Windows de verdade.
