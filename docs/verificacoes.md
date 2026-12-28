# Verificações e critérios

[Índice](README.md)

Cada verificação mede algo no desenho e compara com um critério. Este documento diz o que é medido, qual o limite e de onde ele vem.

## Dois tipos de limite

| Tipo | Exemplo | Consequência |
|---|---|---|
| **Norma ou datasheet** | Junção acima do máximo do regulador | Com valor confirmado, é sempre **Corrigir**. O Claude não pode mudar |
| **Boa prática** | Capacitor a mais de 5 mm do pino | Vai para julgamento: Corrigir, Recomendação, Ensaio ou Aceito |

Os critérios de boa prática são do programa e não têm norma por trás. O relatório os identifica como "Critério de projeto (boa prática)". Eles ficam reunidos em `REGRAS`, no início de `analisador/checagens.py`:

| Critério | Valor |
|---|---|
| Distância do capacitor de desacoplamento | 5 mm |
| Distância do supressor de ESD | 15 mm |
| Trilha do cristal | 10 mm |
| Sinal rápido sem GND | 2 mm |
| Sinal comum sem GND | 5 mm |

## Desacoplamento da alimentação

![Desacoplamento: caminho entre o pino e o capacitor](img/18-regra-desacoplamento.jpg)

**Mede:** a distância pelo cobre entre cada pino de alimentação de um CI e o capacitor mais próximo que liga essa rede ao GND.

**Como:** o programa monta um grafo do cobre da rede (trilhas, malhas, vias e pads) e procura o menor caminho. Não usa a linha reta entre as peças: um capacitor a 2 mm em linha reta pode estar a 15 mm pela trilha.

- Pinos da mesma rede a até 2,5 mm um do outro contam como um ponto só.
- Capacitor abaixo de 5 nF não conta.
- Em regulador conhecido, exige também o capacitor mínimo do datasheet. A falta dele é **Corrigir**.

**Por que importa:** o CI pede corrente em nanossegundos. A indutância da trilha impede que a fonte responda a tempo, e o capacitor perto supre esse intervalo.

## Caminho de retorno pelo GND

![Retorno: a trilha com GND contínuo sob ela](img/12-regra-retorno.jpg)

**Mede:** o maior trecho contínuo da trilha sem GND por perto.

**Conta como GND por perto:**

- cobre de GND na camada vizinha, sob ou sobre a trilha; ou
- cobre de GND na mesma camada, a até 1 mm da borda da trilha e nunca mais longe que a espessura do isolante vizinho.

**Não conta:** ilha pequena de cobre, e 1 mm ao redor das vias e dos pinos passantes da própria rede, onde o furo no plano é obrigatório.

A classe do sinal define o limite:

| Classe | Como é reconhecida | Limite |
|---|---|---|
| Cristal | Há um cristal na rede | 2 mm |
| Rápido | Nome (USB, CLK, SCK, MOSI, MISO, SDIO, QSPI, ETH, RMII, HDMI, LVDS, CANH, CANL…) ou ligação com conector e supressor | 2 mm |
| Comum | Os demais sinais entre CIs, conectores e transistores | 5 mm |
| Lento | LED, botão, pull-up ou configuração | Não avaliado |

Mais de 8 redes comuns com o mesmo problema viram um item só, com o pior caso.

## Proteção contra ESD

![ESD: do conector até o supressor D3](img/13-regra-esd.jpg)

**Mede:** a distância pelo cobre entre o conector e o supressor, e a **ordem**: conector, supressor, CI.

A ordem vale tanto quanto a distância. Se o sinal chega ao CI antes do supressor, a descarga também chega.

Conector interno (barra de pinos, gravação, placa a placa) é "Não se aplica". Conector externo com sinal ligado direto a um CI, sem supressor, vai para julgamento.

## Capacidade de corrente

![Capacidade de corrente da rede de 3,3 V](img/14-regra-corrente.jpg)

**Mede:** o trecho mais estreito do caminho entre a origem da energia e cada carga, e compara com a corrente da rede.

**Limite:** IPC-2221, com elevação de 10 °C:

```
I = k · ΔT^0,44 · A^0,725        A em mil², k = 0,048 (externa) ou 0,024 (interna)
```

**Exemplo:** trilha de 0,7 mm em cobre de 35 µm, camada externa.

```
A = (0,7 / 0,0254) · (0,035 / 0,0254) = 37,97 mil²
I = 0,048 · 10^0,44 · 37,97^0,725 = 1,85 A
```

| Corrente | Resultado |
|---|---|
| Até o limite de 10 °C | Conforme |
| Entre 10 °C e 30 °C | Vai para julgamento |
| Acima de 30 °C, com corrente confirmada | Corrigir |

O cálculo usa a corrente total da rede no trecho mais estreito. É conservador: parte da corrente pode sair antes.

## Dissipação dos reguladores

![Junção do regulador U3](img/15-regra-regulador.jpg)

**Calcula:** a temperatura da junção de regulador linear.

```
P  = (Vin - Vout) · I
Tj = Tambiente + P · θJA
```

**Exemplo do U3 (TLV75533PDBV):** queda de 1,7 V com 54 mA, 0,09 W, θJA de 231,1 °C/W. A junção opera 21 °C acima do ambiente, a 46 °C. O limite térmico corresponde a 255 mA, abaixo da corrente nominal do componente: quem limita é o encapsulamento.

Verifica também a tensão de entrada máxima e a corrente máxima. Acima de 70 % da margem térmica, o item vai para julgamento.

O θJA do datasheet é medido na placa padrão JEDEC. Mais cobre no terminal reduz o valor real.

## Circuito do cristal

![Trilha entre o cristal e o microcontrolador](img/16-regra-cristal.jpg)

**Mede:** o comprimento da trilha entre o cristal e o CI, com limite de 10 mm, e calcula a capacitância de carga:

```
CL = (C1 · C2) / (C1 + C2) + 5 pF
```

Os 5 pF representam a capacitância parasita de trilhas e pinos. A diferença de até 25 % em relação ao CL do cristal é aceita. Referência: nota de aplicação AN2867 da ST.

## Terminação do CAN

![Terminação do barramento CAN](img/17-regra-can.jpg)

**Procura:** resistor de 100 a 130 Ω entre CANH e CANL, direto ou por chave. Referência: ISO 11898-2.

Placa que fica no meio do barramento não deve ter terminação. Por isso a ausência vai para julgamento, e não direto para Corrigir. A regra reconhece transceptor de 8 pinos com CANL no pino 6 e CANH no 7.

## Revisão do circuito

Não é uma regra fixa. É a lista de achados do Claude ao revisar as ligações, com até 15 itens, cada um ligado a componentes e redes que existem na placa. Veja [O Claude no programa](claude.md).

## De regra a conclusão

```mermaid
flowchart TD
    A[Regra mede o desenho] --> B{Atende ao critério?}
    B -->|Sim| OK[Conforme]
    B -->|Não| C{Limite de norma ou datasheet,<br>com valor confirmado?}
    C -->|Sim| X[Corrigir]
    C -->|Não| D{O responsável já aceitou?}
    D -->|Sim| AC[Aceito, registrado pelo responsável]
    D -->|Não| E[Claude julga o ponto]
    E --> F{A decisão se sustenta?}
    F -->|Sim| G[Corrigir, Recomendação, Ensaio ou Aceito]
    F -->|Não| H[Ensaio]
```

"A decisão se sustenta" quer dizer que ela passou pelas [travas da decisão](claude.md#o-que-o-programa-não-aceita).
