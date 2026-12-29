# 8. Esquema ao lado da placa

[Índice](../README.md) · Anterior: [Problemas e soluções](7-problemas.md)

O esquema abre à esquerda e a placa em 3D fica à direita. **O que você clica em um aparece no outro.**

![Esquema aberto ao lado da placa](../img/40-esquema.jpg)

## Abrir

Se o arquivo do esquema está na mesma pasta da placa, ele abre sozinho no fim da análise.

| Programa | O que o Analisador procura |
|---|---|
| KiCad | O `.kicad_sch` com o mesmo nome da placa, e as folhas que ele chama |
| Altium | O `.PrjPcb` da pasta que contém a placa, e os `.SchDoc` dele |
| Eagle e Fusion | O `.sch` com o mesmo nome da placa |
| Projeto em `.zip` | O esquema dentro do mesmo `.zip` |

Se ele estiver em outro lugar, selecione **Esquema** na barra superior e depois **Abrir esquema**. A escolha fica guardada para essa placa. Um esquema de outro projeto é recusado.

O esquema também é aberto **somente para leitura**.

## Clicar

| Clique em | O que acontece |
|---|---|
| Componente no esquema | A câmera vai até ele na placa, e os dados dele aparecem à direita |
| Fio, etiqueta ou pino | A rede inteira acende no esquema e no cobre da placa |
| Componente ou trilha no 3D | O esquema vai até ele e muda de folha, se for preciso |
| Item da lista | Os componentes e as redes do item acendem nos dois |
| Bloco de uma folha | Abre essa folha |
| Área vazia | Limpa a seleção |

![Componente U3 selecionado nos dois lados](../img/42-esquema-componente.jpg)

Rede selecionada:

![Rede CAN_TX destacada no esquema e na placa](../img/43-esquema-rede.jpg)

O item *Corrigir* do exemplo, com o U2, o C4 e a ligação entre eles:

![Item a corrigir no esquema e na placa](../img/41-esquema-item.jpg)

Nos mapas também funciona. Aqui, o U2 no mapa térmico:

![Mapa térmico com o esquema ao lado](../img/44-esquema-mapa.jpg)

## Mover e aproximar

| Ação | Como |
|---|---|
| Mover | Arrastar, ou as setas do teclado |
| Aproximar e afastar | Roda do mouse, ou `+` e `-` |
| Ver a folha inteira | **Ajustar**, ou a tecla Home |
| Trocar de folha | Lista ao lado do nome do arquivo. O ponto (●) marca as folhas que contêm a seleção |
| Mudar o tamanho dos painéis | Arrastar a divisória. Dois cliques dividem ao meio |
| Ocultar | **×** ou o botão **Esquema**. O programa lembra da escolha |

A barra com os dados da placa e as condições continua à esquerda. O botão **‹** recolhe, e **Placa e condições** traz de volta. Em janela estreita ela fica recolhida.

## Esquema e placa diferentes

Quando os dois não combinam, uma linha amarela mostra quantas diferenças existem. Ela lista os componentes que só estão em um deles e os pinos em redes diferentes. O motivo mais comum é ter mudado o esquema sem atualizar a placa. No KiCad, use **Ferramentas > Atualizar PCB a partir do Esquema**.

Ao salvar o esquema no programa de projeto, ele é recarregado aqui em poucos segundos, na mesma posição.

## O que não abre

- Esquema do KiCad 5 ou mais antigo. Abra no KiCad atual e salve.
- Esquema do Altium em formato de texto (ASCII). Salve no formato binário.
- PDF ou imagem do esquema.
