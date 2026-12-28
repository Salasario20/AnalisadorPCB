# Métodos dos mapas

[Índice](README.md)

São cálculos de engenharia sobre o cobre real da placa. Não são um simulador de campo completo. O código está em `analisador/mapas.py`, e o cálculo pesado, em [Rust](nucleo-rust.md).

## Constantes

| Grandeza | Valor |
|---|---|
| Condutividade térmica do cobre | 385 W/m·K |
| Condutividade térmica do FR-4 | 0,3 W/m·K |
| Troca com o ar, por face | 10 W/m²·K (ar parado, convecção mais radiação) |
| Resistividade do cobre a 20 °C | 1,72 × 10⁻⁸ Ω·m |
| Metalização das vias | 20 µm |
| εr do isolante, quando não declarado | 4,5 |

## Mapa térmico

![Mapa térmico](img/22-mapa-calor.jpg)

A placa é dividida em cerca de 30 mil células, com lado mínimo de 0,4 mm. Cada célula troca calor com as vizinhas pelo cobre e pelo FR-4, e com o ar pelas duas faces:

```
Σ G_ij · (T_i - T_j) + 2 · h · A · (T_i - T_amb) = P_i

G_ij = k_FR4 · espessura + Σ camadas (k_cobre · espessura do cobre · fração de cobre na divisa)
```

A potência de cada componente é distribuída na área dos pads dele.

| Componente | Potência |
|---|---|
| CI | Tensão × corrente de cada rede de alimentação |
| Regulador linear | (Vin - Vout) × corrente de saída |
| Conversor chaveado | Potência de saída × (1/rendimento - 1) |
| LED | Queda direta × corrente |
| Resistor de LED | R × I² |

**Hipóteses:** regime permanente, consumo máximo simultâneo, sem gabinete, sem ventilação e sem dissipador. A placa é tratada como uma lâmina: a diferença de temperatura entre as faces é desprezada.

**Verificação:** `test_calor_conserva_energia` confere que o calor que entra é igual ao que sai para o ar.

## Laços de corrente

![Laço de corrente](img/25-mapa-lacos-detalhe.jpg)

Em alta frequência a corrente volta pelo caminho de menor indutância, que é o GND mais próximo da trilha.

1. **Ida:** caminho do sinal pelo cobre, do CI ao destino.
2. **Volta:** menor caminho pelo GND de qualquer camada, com custo que cresce ao se afastar da trilha (Dijkstra). Um corte no plano obriga a volta a contornar.
3. **Área:** altura até o plano × comprimento, mais a área aberta onde a volta se afasta.
4. **Indutância por metro:**

```
Com plano:        L' = µ0/2π · ln(8s/w + w/4s)
Com GND ao lado:  L' = µ0/π  · ln(4(s + w)/w)
```

s é a distância até o retorno, e w, a largura da trilha.

5. **Campo irradiado** de laço pequeno, com reflexão no solo:

```
E = 2,63 × 10⁻¹⁴ · f² · A · I / r        1 mA, 100 MHz, 3 m
```

O valor é comparado com 100 µV/m (CISPR 32, classe B, a 3 m) como **referência de ordem de grandeza**. Ele supõe 1 mA de uma única frequência. Não é previsão de ensaio: em produto real, o cabo costuma irradiar mais que a placa.

6. **λ/20:** frequência em que a trilha deixa de ser curta em relação ao comprimento de onda.

**Verificação:** `test_volta_contorna_a_fenda` faz um corte no plano e confere que área e indutância crescem.

## Impedância

![Impedância](img/26-mapa-impedancia.jpg)

Em cada trecho de cerca de 1,5 mm o programa procura o GND acima, abaixo e ao lado e escolhe a estrutura:

| O que há em volta | Estrutura | Equação |
|---|---|---|
| Plano em uma camada vizinha | Microstrip | Hammerstad |
| Plano e GND ao lado | Guia coplanar com plano | Integrais elípticas; vale o menor entre ela e a microstrip |
| GND só ao lado | Guia coplanar sem plano | Integrais elípticas |
| Plano acima e abaixo | Stripline | IPC-2141, pelo plano mais próximo |
| Nada | Sem cálculo | Trecho cinza |

**Par diferencial**, reconhecido pelo nome (`DP`/`DM`, `CANH`/`CANL`, `_P`/`_N`, `+`/`-`):

```
Zdif = 2 · Z0 · (1 - 0,48 · e^(-0,96 · s/h))
```

| Par | Nominal | Comprimento a partir do qual importa |
|---|---|---|
| USB (Full Speed) | 90 Ω | 100 mm |
| CAN | 120 Ω | 1000 mm |
| Outros | 100 Ω | 25 mm |

Diferença de até 25 % do nominal é conforme. Sinal rápido isolado com mais de 25 mm e mais de 5 mm sem GND vai para julgamento.

> A avaliação de USB vale para **Full Speed, 12 Mb/s**. Em High Speed (480 Mb/s) o comprimento crítico é muito menor, e o par precisa de projeto controlado.

**Precisão:** 10 a 15 %, típica dessas equações. A máscara de solda não entra. `test_formulas_de_impedancia` compara as equações com o campo elétrico resolvido por diferenças finitas. Para impedância controlada, use o cálculo do fabricante com o empilhamento real.

## Queda de tensão

![Queda de tensão](img/29-mapa-queda-detalhe.jpg)

O cobre de cada rede vira uma malha de resistores, camada por camada, com cerca de 45 mil células no total. As vias ligam as camadas como tubos de cobre:

```
Condutância entre células = espessura / ρ · fração de cobre na divisa
Via: G = π · d · 20 µm / (ρ · altura)
```

A origem fica presa em 0 V de queda, cada carga retira a corrente dela, e o sistema linear dá a queda em cada ponto.

**A fração na divisa** entre duas células, e não a área da célula, é o que torna o resultado independente da inclinação da trilha. Até a versão 0.7.3 a trilha inclinada virava uma escada, e a resistência saía de 13 % a 124 % maior.

**Verificações:**

- `test_queda_de_tensao_bate_com_ohm`: trilha de 40 × 0,5 mm em 35 µm tem de dar 39,3 mΩ.
- `test_resistencia_nao_depende_da_inclinacao`: erro máximo de 3,5 % em qualquer ângulo.

**Hipóteses:** corrente contínua, cobre a 20 °C. O cobre a 60 °C tem resistência cerca de 16 % maior. O retorno pelo GND não está incluído.

## Escala de cores

Azul, verde, amarelo, laranja e vermelho, do menor para o maior valor **da própria placa**. A cor não indica reprovação: leia a legenda e a situação do item.
