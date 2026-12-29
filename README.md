# Analisador de PCB

*[English](README.en.md) · [Deutsch](README.de.md)*

[![Testes](https://github.com/Salasario20/AnalisadorPCB/actions/workflows/testes.yml/badge.svg)](https://github.com/Salasario20/AnalisadorPCB/actions/workflows/testes.yml)

**Encontre os erros da placa antes de mandar fabricar.**

**[Baixar para Windows](https://github.com/Salasario20/AnalisadorPCB/releases/latest)** · [Como instalar](docs/guia/1-instalacao.md) · [Ver um relatório pronto](docs/Exemplo%20de%20relatorio%20tecnico.pdf) · [Documentação](docs/README.md)

O DRC passou sem nenhum erro. A placa chega da fábrica, você solda tudo, e ela reinicia sozinha, esquenta ou perde a comunicação.

Isso acontece porque o DRC confere se a placa *pode ser fabricada*: distância entre trilhas, tamanho de furo, ligação faltando. Ele não avisa que o capacitor ficou longe do CI, que o sinal da USB cruza um corte no GND ou que o regulador vai trabalhar quente demais. Esses erros costumam aparecer só na bancada, quando corrigir já significa outra fabricação, outro frete e mais semanas de espera.

Dá para conferir tudo isso à mão. Só que é preciso abrir o datasheet de cada CI, somar o consumo de cada rede, medir trilha por trilha, calcular temperatura e impedância em ferramentas separadas e depois escrever o relatório. Com prazo curto, essa conferência é a primeira coisa a ser cortada.

**O Analisador de PCB faz essa conferência a partir do próprio arquivo da placa.** Você abre o projeto, e ele mostra na placa em 3D onde está cada problema, por que é um problema e como corrigir. No fim, gera um relatório técnico em PDF para entregar ao cliente ou ao chefe.

![Resultado da análise com a placa em 3D, a lista de pontos e a descrição do circuito](docs/img/07-resultado.jpg)

> **Seu projeto não é alterado.** O arquivo é aberto só para leitura. Nem o programa nem a IA mexem na placa: eles apontam, e quem corrige é você.

## Um exemplo real

Esta é uma placa de verdade, uma interface CAN para USB com 41 componentes. O capacitor C4 está no esquema, está ligado na rede certa e parece perto do U2. Seguindo o cobre, porém, são **11,2 mm de trilha** até o pino de alimentação, e o recomendado é até 5 mm. O DRC não acusa isso, porque a ligação existe.

![Item a corrigir: a trilha entre o pino 3 do U2 e o capacitor C4 aparece destacada na placa](docs/img/08-item-corrigir.jpg)

O programa mediu o caminho, destacou a trilha e explicou o efeito e a correção. Você não precisou procurar.

## O que muda no seu trabalho

| O que você precisa saber | Conferindo à mão | Com o Analisador |
|---|---|---|
| Quanto cada alimentação consome | Abrir os datasheets e somar CI por CI | Soma o consumo máximo dos componentes e segue os reguladores até a entrada |
| Se o capacitor está perto do pino | Medir cada trilha no editor | Mede pelo cobre, em todos os CIs |
| Se o retorno pelo GND está inteiro | Alternar camadas e procurar cortes a olho | Mostra o trecho exato em que falta GND |
| Onde fica na placa o que está no esquema | Alternar entre duas janelas e procurar pelo nome | Um clique mostra nos dois ao mesmo tempo |
| Se algum componente vai esquentar | Calcular um por um ou usar um simulador | Mapa térmico da placa inteira |
| Se a trilha aguenta a corrente | Achar o ponto mais estreito e usar uma calculadora | Encontra o ponto mais estreito e compara com a corrente da rede |
| Impedância e queda de tensão | Outra calculadora, trilha por trilha | Mapas prontos, com o valor de cada trecho |
| O documento para entregar | Escrever e montar as figuras | PDF com parecer, mapas, justificativas e plano de ensaios |

## Como funciona

1. **Abra a placa.** KiCad, Altium, Eagle, Fusion, ODB++ ou IPC-2581. Não é preciso preencher formulário antes.
2. **Aguarde a análise.** O programa mede e calcula. Depois o Claude, com a sua própria conta, estuda o circuito, consulta datasheets e conclui cada ponto. O tempo previsto aparece na tela.
3. **Veja o que corrigir.** Clique em um item, e a câmera vai até o lugar na placa. O esquema, aberto ao lado, mostra o mesmo ponto.
4. **Emita o relatório.** Um PDF formal, com o responsável técnico e a revisão do projeto.

**O cálculo não depende da opinião da IA.** Distância, corrente, temperatura e impedância saem da geometria do arquivo. Se um limite de norma ou de datasheet for ultrapassado, o item fica como *Corrigir*, mesmo que o Claude discorde.

## O esquema junto com a placa

O esquema abre ao lado do 3D. Clique em um componente ou em um fio de um lado, e o mesmo item acende no outro. Você não precisa mais alternar entre duas janelas procurando onde fica o U3 ou para onde vai aquela trilha.

![Esquema à esquerda e placa em 3D à direita, com o U2, o C4 e a ligação entre eles destacados nos dois](docs/img/41-esquema-item.jpg)

Funciona com esquemas do KiCad, do Altium e do Eagle, com várias folhas. [Como usar](docs/guia/8-esquema.md).

## Os quatro mapas

| Mapa térmico | Laços de corrente |
|---|---|
| ![Mapa térmico da placa](docs/img/22-mapa-calor.jpg) | ![Laço de um sinal: ida em laranja e retorno em azul](docs/img/25-mapa-lacos-detalhe.jpg) |

| Impedância | Queda de tensão |
|---|---|
| ![Impedância de cada trecho de trilha](docs/img/26-mapa-impedancia.jpg) | ![Queda de tensão da rede de 5 V](docs/img/29-mapa-queda-detalhe.jpg) |

## O relatório

Um documento formal, para anexar ao projeto ou apresentar em reunião. Veja o [exemplo completo, com 15 páginas](docs/Exemplo%20de%20relatorio%20tecnico.pdf).

| Capa com o parecer | Resultado das verificações |
|---|---|
| ![Capa do relatório técnico](docs/img/pdf-01.jpg) | ![Página do relatório com o resultado das verificações](docs/img/pdf-03.jpg) |

> Os textos atribuídos ao Claude nos prints são **respostas de exemplo**, escritas à mão ([tools/exemplo](tools/exemplo)). As medidas, o 3D, os mapas e o PDF são o programa calculando.

## Antes de instalar

| | |
|---|---|
| **Sistema** | Windows 10 e 11, 64 bits. No Linux roda pelo código, sem instalador |
| **Precisa de** | Uma conta do Claude com o Claude Code (plano pago ou API) para concluir a análise |
| **Abre** | KiCad, Altium, Eagle, Fusion, ODB++ e IPC-2581. Allegro, PADS, P-CAD e CADSTAR com o KiCad 10 instalado |
| **Idiomas** | Português, inglês e alemão, na tela, no relatório, no manual e no instalador |
| **Situação** | Versão 0.10.1, em desenvolvimento ([histórico](CHANGELOG.md)). Usado em um projeto real e testado com [193 arquivos públicos](docs/placas-publicas.md) |
| **Licença** | [GPL-3.0 ou mais nova](LICENSE) |

## Instalar

1. Baixe o `AnalisadorPCB-Setup-X.Y.Z.zip` da [versão mais nova](https://github.com/Salasario20/AnalisadorPCB/releases/latest) e descompacte.
2. Execute o instalador. Ele leva tudo junto, inclusive o Python, e não pede administrador.
3. Na primeira abertura, conecte a sua conta do Claude. O programa conduz esse passo.

O instalador não tem assinatura digital, e por isso o Windows pode mostrar um aviso de editor desconhecido: clique em **Mais informações** e em **Executar assim mesmo**. O passo a passo com imagens está em [Instalação](docs/guia/1-instalacao.md).

Achou um defeito? [Abra um relato](https://github.com/Salasario20/AnalisadorPCB/issues). Veja antes [o que enviar](docs/guia/7-problemas.md#ao-relatar-um-defeito).

## Rodar pelo código

Precisa do Python 3.10 ou mais novo e do [Rust](https://rustup.rs).

```bash
git clone https://github.com/Salasario20/AnalisadorPCB.git
cd AnalisadorPCB
pip install -r requirements.txt
python tools/compilar_nucleo.py       # compila o cálculo em Rust para este computador
python main.py                        # abre o programa
python main.py testes/Sniffer-CAN.kicad_pcb
```

A biblioteca de modelos 3D (70 MB) não fica no repositório. Sem ela o programa funciona, e o componente aparece com a forma simplificada quando o modelo não está no KiCad instalado. Veja [Modelos 3D](docs/3d-e-video.md#de-onde-vêm-os-modelos).

## Documentação

| Para quem | Documentos |
|---|---|
| Quem vai **usar** | [Instalação](docs/guia/1-instalacao.md) · [Abrir a placa e analisar](docs/guia/2-analise.md) · [Entender o resultado](docs/guia/3-resultado.md) · [Os quatro mapas](docs/guia/4-mapas.md) · [Relatório em PDF](docs/guia/5-relatorio.md) · [Configurações e idiomas](docs/guia/6-configuracoes.md) · [Problemas e soluções](docs/guia/7-problemas.md) · [Esquema ao lado da placa](docs/guia/8-esquema.md) |
| Quem quer **conferir as contas** | [Verificações e critérios](docs/verificacoes.md) · [Métodos dos mapas](docs/metodos.md) · [Consumo](docs/consumo.md) · [Limitações](docs/limitacoes.md) |
| Quem quer saber **o que a IA faz** | [O Claude no programa: travas, dados enviados e decisões](docs/claude.md) |
| Quem vai **mexer no código** | [Arquitetura](docs/arquitetura.md) · [Desenvolvimento](docs/desenvolvimento.md) · [Leitores de arquivo](docs/formatos.md) · [Cálculo em Rust](docs/nucleo-rust.md) · [3D e vídeo](docs/3d-e-video.md) · [Traduções](docs/traducoes.md) |
| Quem quer **ver exemplos** | [Placas públicas testadas](docs/placas-publicas.md) · [Exemplo de relatório (PDF)](docs/Exemplo%20de%20relatorio%20tecnico.pdf) |

Manual de uso em PDF: [português](docs/Analisador%20de%20PCB%20-%20Manual.pdf), [inglês](docs/PCB%20Analyzer%20-%20Manual%20%28English%29.pdf) e [alemão](docs/PCB%20Analyzer%20-%20Handbuch%20%28Deutsch%29.pdf). O índice completo está em [docs](docs/README.md).

## Organização

```
main.py                 abre o programa
analisador/             o programa em Python
  web/                  a tela (HTML, CSS e three.js); web/fonte/ é o código, web/app.js é o gerado
  idiomas/              traduções para inglês e alemão
nativo/                 cálculo pesado em Rust
testes/                 testes automáticos e a placa de exemplo
tools/                  build, instalador, manuais, prints e teste em lote
docs/                   documentação, manuais em PDF e prints
```

## Testes

```bash
pip install -r requirements-dev.txt
python -m pytest testes           # 90 testes
python main.py --autoteste        # confere a instalação e sai
```

## O que ele não faz

Não substitui o DRC, a medição no protótipo nem os ensaios de certificação. Não calcula o campo irradiado por cabos nem a temperatura dentro de gabinete. A análise do Claude pode conter erro: o responsável técnico deve ler as justificativas antes de assinar. A lista completa está em [Limitações](docs/limitacoes.md).

## Licença

Copyright (C) 2026 Salasario20.

Programa livre, com licença [GPL-3.0 ou mais nova](LICENSE), sem garantia. Quem distribuir, com ou sem mudanças, tem que manter o nome do autor e entregar o código com a mesma licença.

O projeto usa peças de terceiros, cada uma com a sua licença. A lista está em [AVISOS-DE-TERCEIROS.md](AVISOS-DE-TERCEIROS.md).

Este projeto não é da Anthropic nem tem vínculo com ela. Claude e Claude Code são da Anthropic. KiCad, Altium, Eagle, Fusion, Allegro, PADS, P-CAD e CADSTAR são marcas dos respectivos donos.
