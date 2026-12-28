# Consumo por rede

[Índice](README.md)

O programa calcula sozinho quanto cada rede de alimentação fornece. A conta aparece aberta, parcela por parcela, com a origem de cada número.

![Consumo da rede de 5 V](img/21-rede-consumo.jpg)

## A regra: sempre o máximo

Cada componente entra com o consumo máximo, todos ao mesmo tempo. O resultado é maior que o consumo típico e serve para dimensionar trilha, regulador e dissipação. Não serve para estimar a duração de bateria.

## De onde vem cada parcela

| Carga | Cálculo | Origem |
|---|---|---|
| CI conhecido | Consumo máximo do datasheet, com tabela e página | `DATASHEETS`, em `pecas.py` |
| CI lido em datasheet | Valor com o trecho localizado no PDF | Consulta da análise |
| CI sem datasheet lido | Estimativa do Claude | Marcado como "Estimativa de projeto" |
| LED com resistor | (V - queda do LED) / R | Calculado |
| Resistor de 1 kΩ para cima | V / R, no pior caso | Calculado |
| Regulador linear | A mesma corrente da saída | Soma da rede de saída |
| Conversor chaveado | Vout · Iout / (rendimento · Vin) | Soma da saída e rendimento |
| Qualquer rede | Valor medido | Digitado pela pessoa |

**Prevalece, nesta ordem:** valor digitado, datasheet conferido, estimativa do Claude.

A soma sobe pela árvore de alimentação:

```mermaid
flowchart LR
    USB[USB 5 V] --> F1[F1, fusível]
    F1 --> R5["+5V: 128 mA"]
    R5 --> U2["U2, CAN: 70 mA"]
    R5 --> D1["D1, LED: 3,4 mA"]
    R5 --> U3["U3, regulador: 54 mA"]
    U3 --> R3["+3.3V: 54 mA"]
    R3 --> U5["U5, microcontrolador"]
    R3 --> L[LEDs]
```

## LEDs

A corrente depende da queda direta, que muda com a cor e com a unidade. Uma faixa só vale para todo o programa:

| Cor no nome do componente | Queda mínima | Queda máxima |
|---|---|---|
| Azul, branco | 2,7 V | 3,2 V |
| Vermelho, infravermelho | 1,7 V | 2,3 V |
| Amarelo, laranja, âmbar | 1,8 V | 2,4 V |
| Verde ou não informada | 1,8 V | 3,2 V |

O cálculo usa a **queda mínima**, que dá a maior corrente. A faixa do verde é larga porque existem duas tecnologias com essa cor.

**LEDs em série:** o programa segue o caminho até o GND, soma as quedas e os resistores e conta a corrente uma vez. Em uma barra de 24 V com 7 LEDs e 100 Ω, considerar um LED só daria 222 mA; com os sete, são 114 mA.

**Exemplo:** D2, branco, com 68 Ω em 3,3 V.

```
Mínima: (3,3 - 3,2) / 68 = 1,5 mA
Máxima: (3,3 - 2,7) / 68 = 8,8 mA
```

## Tensão das redes

A tensão vem do nome (`+3.3V`, `3V3`, `VCC_1V8_IO`, `VBUS`), do Claude ou do que foi digitado. Rede de sinal com tensão no nome, como `I2C_SCL_1V8`, não é tratada como alimentação.

Do outro lado de um fusível ou ferrite, a rede continua sendo alimentação. Do outro lado do indutor de um conversor fica o nó de comutação, que não é.

## O que fica de fora

- Carga ligada em conector: o programa avisa quais conectores não entraram na soma.
- Transistor que comanda carga externa, sem estimativa.
- Pico de partida e corrente de carga de capacitor.
