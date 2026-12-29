# 3. Entender o resultado

[Índice](../README.md) · Anterior: [Abrir a placa e analisar](2-analise.md) · Próximo: [Os quatro mapas](4-mapas.md)

![Tela de resultado](../img/07-resultado.jpg)

| Área | Conteúdo |
|---|---|
| **Esquerda** | Dimensões, temperatura ambiente, espessura do cobre, consumo por rede e o que mostrar no 3D |
| **Centro** | A placa. O número colorido é o mesmo da lista |
| **Esquema** | Abre entre a esquerda e o centro quando o arquivo está junto da placa. Veja [Esquema ao lado da placa](8-esquema.md) |
| **Direita** | Descrição do circuito, filtro por situação e lista de itens |

## As situações

| Situação | Significado | Muda o parecer |
|---|---|---|
| **Corrigir** | Impede a fabricação: não funciona, sai do limite, causa dano ou não permite gravar | Sim |
| **Recomendação** | A placa funciona e nada opera fora do limite, mas há melhoria possível | Não |
| **Ensaio** | Só a medição no protótipo confirma. Traz procedimento e critério de aprovação | Não |
| **Aceito** | Não atingiu o critério geral, com justificativa técnica para este circuito | Não |
| **Conforme** | Atende ao critério | Não |

Não existe "ponto de atenção": todo item tem uma conclusão.

### Corrigir

![Item a corrigir: a trilha entre o pino e o capacitor em destaque](../img/08-item-corrigir.jpg)

O caminho medido fica em branco, e a rede, em laranja. **Resultado** é o valor medido; **Critério**, o limite; **Origem**, de onde veio o número; **Referência**, a norma, o datasheet ou a prática adotada.

### Recomendação

![Recomendação sobre o LED branco](../img/09-item-recomendacao.jpg)

### Ensaio

![Item que depende de medição no protótipo](../img/10-item-ensaio.jpg)

### Aceito

![Item aceito com justificativa técnica](../img/11-item-aceito.jpg)

## Aceitar com justificativa

O projetista pode discordar. **Aceitar com justificativa** registra a decisão, e o relatório a identifica como registrada pelo responsável.

![Janela para registrar a justificativa](../img/19-aceitar.jpg)

Se o valor medido mudar em uma revisão da placa, o aceite deixa de valer, porque foi dado para outro valor. **Remover aceite** volta à conclusão original.

## Clicar para entender

**Em um componente:** função, itens relacionados, parâmetros usados no cálculo e pinos.

![Detalhes do regulador U3, com os parâmetros do datasheet](../img/20-componente.jpg)

O valor digitado em um parâmetro prevalece sobre o datasheet e sobre a estimativa. **Consultar datasheet** lê um PDF escolhido ou busca na internet, e mostra cada valor com a página e o trecho antes de aplicar.

**Em uma rede:** comprimento, larguras, capacidade e a conta do consumo, componente por componente.

![Consumo da rede de 5 V, com a origem de cada parcela](../img/21-rede-consumo.jpg)

## A placa em 3D

| Ação | Comando |
|---|---|
| Girar | Arrastar |
| Mover | Botão direito |
| Aproximar | Roda do mouse |
| Selecionar | Clique |

| De cima | De baixo |
|---|---|
| ![Vista de cima](../img/30-vista-cima.jpg) | ![Vista de baixo](../img/31-vista-baixo.jpg) |

| Sem os componentes | Outra cor de máscara |
|---|---|
| ![Só o cobre e a serigrafia](../img/32-sem-componentes.jpg) | ![Placa preta](../img/33-cor-preta.jpg) |

## Perguntar ao Claude

A aba **Perguntar ao Claude** responde sobre a placa aberta, com os dados medidos. O botão existe também em cada item e já leva o assunto.

![Pergunta sobre o capacitor C4 (resposta de exemplo)](../img/34-perguntar.jpg)

Nessa conversa o Claude não tem acesso a arquivos, comandos nem internet.

## Corrigir e reabrir

Deixe o programa aberto enquanto corrige. Ao salvar a placa, ele percebe, mede de novo e reavalia só o que mudou. Se o circuito mudar, selecione **Analisar novamente**.

Próximo: [Os quatro mapas](4-mapas.md)
