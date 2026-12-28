# 4. Os quatro mapas

[Índice](../README.md) · Anterior: [Entender o resultado](3-resultado.md) · Próximo: [Relatório em PDF](5-relatorio.md)

As abas sobre a placa trocam de mapa. A legenda mostra a escala, e a lista da direita traz os casos do maior para o menor. O clique em um item, componente ou trilha aponta o lugar na placa.

As equações estão em [Métodos dos mapas](../metodos.md).

## Mapa térmico

**Pergunta que responde:** onde a placa esquenta e quanto, com todos os componentes no consumo máximo ao mesmo tempo?

![Mapa térmico](../img/22-mapa-calor.jpg)

A escala começa no ponto mais frio da placa, e não no ambiente. Um vermelho a 41 °C é apenas o ponto mais quente desta placa: leia sempre o número da legenda.

![Detalhe do transceptor U2 no mapa térmico](../img/23-mapa-calor-detalhe.jpg)

O valor é a temperatura **da placa** sob o componente. A junção dos reguladores é calculada à parte, na [verificação de dissipação](../verificacoes.md#dissipação-dos-reguladores). O critério é 85 °C na superfície.

## Laços de corrente

**Pergunta que responde:** por onde a corrente volta, e que área o laço forma?

![Distância de cada trilha até o GND](../img/24-mapa-lacos.jpg)

No mapa geral, a cor é a distância até o GND de retorno. Ao selecionar uma rede, aparece o laço: ida em **laranja**, retorno em **azul** e a área entre os dois.

![Laço da rede CAN_S](../img/25-mapa-lacos-detalhe.jpg)

Laço maior significa mais indutância, mais emissão e mais sensibilidade a ruído. O retorno se afasta da trilha quando o plano de GND está cortado embaixo dela.

| Tipo de laço | Critério |
|---|---|
| Pino de alimentação até o capacitor | 15 mm² |
| Cristal | 40 mm² |
| Sinal rápido | 60 mm² |
| Sinal comum | 150 mm² |

São critérios práticos do programa, sem norma por trás.

## Impedância

**Pergunta que responde:** qual a impedância característica de cada trecho, e ela importa nesse comprimento?

![Impedância de cada trilha](../img/26-mapa-impedancia.jpg)

![Par diferencial da USB](../img/27-mapa-impedancia-detalhe.jpg)

Impedância diferente do nominal não é defeito por si só. Em trilha curta para a velocidade do sinal, a reflexão é desprezível, e o item sai como conforme com essa explicação. Trecho cinza não tem GND próximo para o cálculo.

## Queda de tensão

**Pergunta que responde:** quanto da tensão se perde no cobre entre a origem e cada carga?

![Queda de tensão](../img/28-mapa-queda.jpg)

![Rede de 5 V, da entrada até o U2](../img/29-mapa-queda-detalhe.jpg)

O critério é 3 % da tensão da rede. O cálculo cobre o caminho de ida; a queda no GND não está incluída.

Próximo: [Relatório em PDF](5-relatorio.md)
