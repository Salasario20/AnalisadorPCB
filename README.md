# Analisador de PCB

*[English](README.en.md) · [Deutsch](README.de.md)*

Programa de Windows que abre o arquivo da placa, mostra em 3D, mede o desenho, calcula consumo, calor, laços de corrente, impedância e queda de tensão, conclui cada ponto com o Claude da própria pessoa e emite um relatório técnico em PDF.

**O arquivo da placa é aberto só para leitura. Nem o programa nem a IA alteram o projeto.**

![Resultado da análise com a placa em 3D, a lista de pontos e a descrição do circuito](docs/img/07-resultado.jpg)

| | |
|---|---|
| **Versão** | 0.9.4 (veja o [histórico](CHANGELOG.md)) |
| **Idiomas** | Português, inglês e alemão, na tela, no relatório, no manual e no instalador |
| **Abre** | KiCad, Altium, Eagle, Fusion, ODB++ e IPC-2581. Allegro, PADS, P-CAD e CADSTAR com o KiCad 10 instalado |
| **Sistema** | Windows 10 e 11, 64 bits. No Linux roda pelo código, sem instalador |
| **Exige** | Uma conta do Claude com o Claude Code (plano pago ou API) para concluir a análise |
| **Situação** | Em desenvolvimento. Usado em uma placa real e testado com 193 arquivos públicos |
| **Licença** | [GPL-3.0 ou mais nova](LICENSE) |

## O que ele faz

- **Mede o cobre de verdade.** Distância pela trilha, menor largura do caminho, trecho sem GND, ordem entre conector, supressor e CI. Não é uma leitura do esquema: é a geometria do arquivo.
- **Descobre o consumo sozinho.** Soma o máximo de cada componente por rede, calcula os LEDs pelo resistor e segue reguladores e conversores até a entrada.
- **Calcula quatro mapas.** Temperatura, laços de corrente, impedância e queda de tensão, com o cálculo pesado em Rust.
- **Conclui cada ponto.** O Claude estuda o circuito, revisa as ligações, consulta datasheets e decide cada item. Um limite de norma ou de datasheet ultrapassado é sempre *Corrigir*, sem depender dele.
- **Emite um documento formal.** Parecer, fundamentação, mapas, itens aceitos com justificativa, plano de ensaios, premissas e métodos.

| Mapa térmico | Laços de corrente |
|---|---|
| ![Mapa térmico da placa](docs/img/22-mapa-calor.jpg) | ![Laço de um sinal: ida em laranja e retorno em azul](docs/img/25-mapa-lacos-detalhe.jpg) |

| Impedância | Queda de tensão |
|---|---|
| ![Impedância de cada trecho de trilha](docs/img/26-mapa-impedancia.jpg) | ![Queda de tensão da rede de 5 V](docs/img/29-mapa-queda-detalhe.jpg) |

| Item a corrigir | Relatório em PDF |
|---|---|
| ![Detalhes de um item a corrigir, com a trilha destacada](docs/img/08-item-corrigir.jpg) | ![Página do relatório técnico](docs/img/pdf-01.jpg) |

> Os textos atribuídos ao Claude nos prints são **respostas de exemplo**, escritas à mão ([tools/exemplo](tools/exemplo)). As medidas, o 3D, os mapas e o PDF são o programa calculando.

## Instalar

O instalador (`AnalisadorPCB-Setup-X.Y.Z.exe`) leva tudo junto, inclusive o Python, e não pede administrador. Quando publicado, fica em **Releases**. O passo a passo, com a conexão do Claude, está em [Instalação](docs/guia/1-instalacao.md).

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
| Quem vai **usar** | [Instalação](docs/guia/1-instalacao.md) · [Abrir a placa e analisar](docs/guia/2-analise.md) · [Entender o resultado](docs/guia/3-resultado.md) · [Os quatro mapas](docs/guia/4-mapas.md) · [Relatório em PDF](docs/guia/5-relatorio.md) · [Configurações e idiomas](docs/guia/6-configuracoes.md) · [Problemas e soluções](docs/guia/7-problemas.md) |
| Quem quer **conferir as contas** | [Verificações e critérios](docs/verificacoes.md) · [Métodos dos mapas](docs/metodos.md) · [Consumo](docs/consumo.md) · [Limitações](docs/limitacoes.md) |
| Quem quer saber **o que a IA faz** | [O Claude no programa: travas, dados enviados e decisões](docs/claude.md) |
| Quem vai **mexer no código** | [Arquitetura](docs/arquitetura.md) · [Desenvolvimento](docs/desenvolvimento.md) · [Leitores de arquivo](docs/formatos.md) · [Cálculo em Rust](docs/nucleo-rust.md) · [3D e vídeo](docs/3d-e-video.md) · [Traduções](docs/traducoes.md) |
| Quem quer **ver funcionando** | [Placas públicas testadas](docs/placas-publicas.md) · [Exemplo de relatório (PDF)](docs/Exemplo%20de%20relatorio%20tecnico.pdf) |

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
python -m pytest testes           # 81 testes
python main.py --autoteste        # confere a instalação e sai
```

## O que ele não faz

Não substitui o DRC, a medição no protótipo nem os ensaios de certificação. Não calcula o campo irradiado por cabos nem a temperatura dentro de gabinete. A análise do Claude pode conter erro: o responsável técnico deve ler as justificativas antes de assinar. A lista completa está em [Limitações](docs/limitacoes.md).

## Licença

Copyright (C) 2026 Salasario20.

Programa livre, com licença [GPL-3.0 ou mais nova](LICENSE), sem garantia. Quem distribuir, com ou sem mudanças, tem que manter o nome do autor e entregar o código com a mesma licença.

O projeto usa peças de terceiros, cada uma com a sua licença. A lista está em [AVISOS-DE-TERCEIROS.md](AVISOS-DE-TERCEIROS.md).

Este projeto não é da Anthropic nem tem vínculo com ela. Claude e Claude Code são da Anthropic. KiCad, Altium, Eagle, Fusion, Allegro, PADS, P-CAD e CADSTAR são marcas dos respectivos donos.
