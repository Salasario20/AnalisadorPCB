# 5. Relatório em PDF

[Índice](../README.md) · Anterior: [Os quatro mapas](4-mapas.md) · Próximo: [Configurações](6-configuracoes.md)

Selecione **Emitir relatório** e preencha a identificação.

![Janela de emissão do relatório](../img/36-emitir.jpg)

Com correção pendente, a janela avisa qual será o parecer e oferece **Ver correções**. O relatório pode ser emitido mesmo assim, e **não omite** a não conformidade.

## O parecer

| Parecer | Condição |
|---|---|
| **Conforme para fabricação do protótipo** | Nenhum item a corrigir |
| **Requer correção antes da fabricação** | Um ou mais itens a corrigir |

Recomendação, ensaio e aceite não mudam o parecer.

## O documento

O exemplo completo está em [Exemplo de relatório técnico (PDF)](../Exemplo%20de%20relatorio%20tecnico.pdf), feito com a placa de exemplo e respostas de exemplo do Claude.

| Capa, com identificação e parecer | Resultado por verificação |
|---|---|
| ![Capa, com identificação e parecer](../img/pdf-01.jpg) | ![Resultado por verificação](../img/pdf-03.jpg) |

| Correções necessárias, com a localização | Análise térmica |
|---|---|
| ![Correções necessárias, com a localização](../img/pdf-04.jpg) | ![Análise térmica](../img/pdf-05.jpg) |

| Laços de maior área | Queda de tensão e consumo |
|---|---|
| ![Laços de maior área](../img/pdf-07.jpg) | ![Queda de tensão e consumo](../img/pdf-10.jpg) |

| Consumo, itens aceitos e melhorias | Plano de ensaios |
|---|---|
| ![Consumo, itens aceitos e melhorias](../img/pdf-11.jpg) | ![Plano de ensaios](../img/pdf-12.jpg) |

| Premissas e parâmetros | Métodos e referências |
|---|---|
| ![Premissas e parâmetros](../img/pdf-14.jpg) | ![Métodos e referências](../img/pdf-15.jpg) |

## O que há em cada seção

| Seção | Conteúdo |
|---|---|
| Identificação e parecer | Placa, revisão, responsável, empresa, data e parecer |
| Objetivo e escopo | O que foi verificado e em quais condições |
| Resultado das verificações | Contagem por verificação e situação |
| Correções necessárias | Cada não conformidade, com imagem, fundamentação e alteração proposta |
| Análises | Térmica, laços, impedância e queda de tensão, com mapa e tabela |
| Consumo por rede | A soma aberta, com a origem de cada valor |
| Itens aceitos | Justificativa técnica de cada um, e quem registrou |
| Melhorias para a próxima revisão | As recomendações |
| Plano de ensaios | O que medir, onde e o critério de aprovação |
| Itens conformes | O que atende ao critério |
| Premissas e parâmetros | Valores adotados e a origem deles |
| Métodos e referências | Equações, normas e o modelo do Claude que respondeu |

Seção sem conteúdo não aparece.

## Antes de assinar

1. Leia as justificativas dos itens **Aceitos**. Elas foram escritas pelo Claude ou registradas por você.
2. Confira as premissas: temperatura ambiente, cobre e cargas externas.
3. Para a versão final sem correções, corrija o projeto, salve a placa e emita novamente.

Próximo: [Configurações](6-configuracoes.md)
