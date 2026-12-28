# 2. Abrir a placa e analisar

[Índice](../README.md) · Anterior: [Instalação](1-instalacao.md) · Próximo: [Entender o resultado](3-resultado.md)

![Tela inicial com os formatos aceitos](../img/04-inicio.jpg)

Selecione **Abrir placa** ou arraste o arquivo para a janela.

## Formatos

| Programa | Arquivo | Observação |
|---|---|---|
| KiCad | `.kicad_pcb` | KiCad 6 ou posterior. Preencha as zonas de cobre (tecla B) e salve antes |
| Altium | `.PcbDoc` | Usa os modelos 3D guardados no arquivo |
| Eagle, Fusion | `.brd` | Eagle 6 ou posterior |
| ODB++ | `.tgz`, `.zip` ou pasta | Exportado pela maioria dos programas |
| IPC-2581 | `.xml`, `.cvg` | Exportado pela maioria dos programas |
| Allegro, PADS, P-CAD, CADSTAR | `.brd`, `.asc`, `.pcb`, `.cpa` | Com o KiCad 10 instalado, que converte uma cópia |

Também abre o arquivo de projeto (`.kicad_pro`, `.PrjPcb`) e um `.zip` que contenha a placa.

**Gerber não é aceito.** Ele traz o desenho do cobre, mas não o nome dos componentes nem das redes. Sem isso não há consumo, calor nem retorno para calcular. Exporte em ODB++ ou IPC-2581.

> **Zonas preenchidas importam.** Uma malha de GND que só tem o contorno no arquivo do KiCad não conta como cobre, e o caminho de retorno aparece interrompido.

## A análise

Começa sozinha. O resultado aparece quando todos os pontos têm conclusão.

![Análise no começo, com o tempo restante previsto](../img/05-analise-comeco.jpg)

| Etapa | O que acontece |
|---|---|
| **Estudo do circuito e do consumo** | O Claude identifica a função da placa, a arquitetura de alimentação e o consumo máximo de cada componente |
| **Revisão das ligações** | Procura erro de circuito: pino de configuração solto, resistor de polarização ausente, nível lógico incompatível, realimentação de conversor |
| **Consulta aos datasheets** | Até 6 componentes, ao mesmo tempo que a revisão. Um valor só entra quando o trecho citado é localizado no PDF do fabricante |
| **Cálculo dos mapas** | O programa calcula temperatura, laços, impedância e queda de tensão |
| **Conclusão de cada ponto** | Cada item fora do critério recebe decisão e fundamentação |

![Análise em andamento, com a descrição do circuito já pronta](../img/06-analise-meio.jpg)

Durante a análise a placa gira devagar. Ao mexer nela com o mouse, o giro para e volta 1,5 segundo depois.

### Tempo previsto

A previsão cresce com o número de componentes e de pontos. Depois de cada análise, o programa compara o previsto com o medido e ajusta a próxima previsão, com um ritmo separado para cada modelo. A primeira previsão é aproximada.

### Interrupção

**Cancelar** encerra os processos do Claude, para não consumir o plano. As etapas concluídas ficam guardadas e não se repetem.

### Próximas aberturas

A placa já analisada abre direto no resultado. O programa refaz só o necessário:

| O que mudou na placa | O que é refeito |
|---|---|
| Nada | Nada |
| Posição de componente, trilha ou malha | As medidas e a conclusão dos pontos que mudaram |
| Componente, valor, encapsulamento ou ligação | A análise completa |

Próximo: [Entender o resultado](3-resultado.md)
