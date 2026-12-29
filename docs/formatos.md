# Leitores de arquivo

[Índice](README.md)

Placa primeiro; os [esquemas](#esquemas) estão no fim.

`abrir.py` decide pelo **conteúdo**, e só depois pela extensão. O mesmo `.brd` pode ser Eagle, Allegro ou KiCad antigo.

| Formato | Módulo | Leitura |
|---|---|---|
| KiCad `.kicad_pcb` | `kicad_pcb.py` | Direta |
| Altium `.PcbDoc` e parentes (CircuitStudio, CircuitMaker, SOLIDWORKS PCB) | `altium.py` | Direta |
| Eagle 6 ou mais novo, Fusion `.brd` | `eagle.py` | Direta |
| ODB++ | `odb.py` | Direta |
| IPC-2581 | `ipc2581.py` | Direta |
| Allegro, PADS, P-CAD, CADSTAR | `abrir.py` | O KiCad 10 instalado converte uma cópia temporária |

## O que cada formato traz

| | KiCad | Altium | Eagle | ODB++ | IPC-2581 |
|---|---|---|---|---|---|
| Nome das redes | Sim | Sim | Sim | Sim | Sim |
| Valor do componente | Sim | Sim | Sim | Depende da exportação | Sim |
| Nome dos pinos (VDD, PA3) | Sim | Não usado | Não usado | Não usado | Não usado |
| Malhas preenchidas | Se salvas | Sim | Só o contorno: o programa preenche | Sim | Sim |
| Modelos 3D | Referência | Dentro do arquivo | Não | Não | Não |

## KiCad

Oficialmente do 6 em diante. Arquivos do 4 e do 5 abrem na maioria dos casos.

- O texto é lido em Rust, que é muitas vezes mais rápido que em Python em placa grande.
- **Malha:** só conta se estiver preenchida e salva. Até fevereiro de 2025, o KiCad gravava o contorno sem a metade externa do traço da borda. O programa repõe essa largura quando o arquivo é dessa época.
- **Camada com nome personalizado:** o número da camada define qual é, não o nome.
- **KiCad 11 (em desenvolvimento):** a posição do componente passou para o bloco `transform`. Já é lido, com base no código-fonte e nos arquivos de teste do KiCad. O formato ainda pode mudar até o lançamento.
- Componente marcado como não montado (DNP) aparece no desenho e fica fora do consumo.

## Altium

O `.PcbDoc` é um contêiner OLE com registros binários.

- **Plano interno** é desenhado em negativo: tudo é cobre, menos o que foi riscado e a folga dos furos.
- **Modelos 3D** guardados no arquivo são extraídos e usados.
- O texto da placa vale mais que o do esquema, porque a pessoa pode ter renumerado.

## Eagle e Fusion

XML. A malha vem só com o contorno. `malhas.py` recalcula o preenchimento com a folga e a prioridade de cada polígono, recorta trilhas, pads e furos de outras redes e descarta ilha solta. Ligação térmica não é desenhada: o pad da mesma rede encosta direto na malha.

## ODB++

Aceita `.tgz`, `.zip`, `.tar` e pasta, inclusive com arquivos internos no formato `.Z`. A unidade da espessura varia de programa para programa: o leitor escolhe a que dá uma camada possível.

## IPC-2581

XML aberto, exportado por vários programas. Foi o primeiro formato do projeto e serve de referência: a mesma placa é lida pelo `.kicad_pcb` e pelo IPC-2581, e os resultados têm de ser iguais.

## Esquemas

| Formato | Módulo | Observação |
|---|---|---|
| KiCad 6 ou mais novo `.kicad_sch` | `esquema.py` | Folhas hierárquicas, folha repetida, símbolo com várias partes, pinos empilhados, barramento |
| Altium `.SchDoc` | `esquema_outros.py` | Folhas pelo `.PrjPcb`; canais repetidos |
| Eagle 6 ou mais novo, Fusion `.sch` | `esquema_outros.py` | Várias folhas e módulos |

**Conferência das ligações:** a netlist de 5 projetos públicos de KiCad (bitaxeUltra, candleLightFD, HackRF One, moteus c1 e ESP32-EVB) foi comparada com a do `kicad-cli` 7. As 766 redes ficaram idênticas. Nas 7 placas de Altium e Eagle conferidas, nenhum pino ficou em rede diferente da placa.

ODB++ e IPC-2581 não trazem esquema, mas aceitam um escolhido à mão: a placa em IPC-2581 funciona com o `.kicad_sch` do projeto.

## Por que não Gerber

O Gerber descreve o desenho de cada camada para a fábrica. Ele não diz que um retângulo é o pino 3 do U2 nem que uma trilha é a rede de 3,3 V. Sem isso não há consumo, retorno, ESD nem revisão de circuito.

## Acrescentar um formato

1. Um módulo com uma função que recebe o caminho e devolve `Placa`, em milímetros e com Y para cima.
2. Uma linha em `abrir.py` que reconheça o conteúdo.
3. Erro para a pessoa sempre com `ErroDeLeitura`, dizendo o que fazer.
4. Conferência contra outro programa: mesmo comprimento total de trilha, mesmo número de furos e pads, e **nenhum curto entre redes diferentes**. Curto na leitura quase sempre indica giro, espelho ou unidade errada.
5. Um teste com um arquivo pequeno, feito para o teste ou de licença compatível.
