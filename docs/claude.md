# O Claude no programa

[Índice](README.md)

O que a IA faz, o que ela recebe, o que ela não consegue fazer e quem tem a última palavra.

## A divisão do trabalho

| O programa | O Claude |
|---|---|
| Mede distâncias, larguras e trechos sem GND | Entende a função da placa e de cada componente |
| Calcula consumo, temperatura, laços, impedância e queda | Estima o consumo que não está em datasheet conhecido |
| Aplica limite de norma e de datasheet | Revisa as ligações à procura de erro de circuito |
| Recusa resposta incoerente | Decide e justifica cada ponto fora do critério |
| Escreve os números | Escreve a fundamentação |

O Claude não calcula distância, temperatura nem impedância. Esses números saem do programa.

## Como a conexão funciona

O programa chama o **Claude Code oficial**, instalado e conectado pela própria pessoa. Não existe servidor do Analisador, chave de API embutida nem repasse de conta. Cada pessoa usa o próprio plano.

O modelo é escolhido pela família (`opus`, `sonnet`, `fable`), e o Claude Code usa a versão mais nova. O nome completo do modelo que respondeu fica registrado no relatório.

## As perguntas

```mermaid
sequenceDiagram
    participant P as Programa
    participant C as Claude
    participant F as Site do fabricante
    P->>C: 1. Circuito e consumo (lista de componentes e ligações)
    C-->>P: Função, tensões, consumo máximo
    par ao mesmo tempo
        P->>C: 2. Revisão das ligações
        C-->>P: Até 15 achados
    and
        P->>C: 3. Datasheet (só o código do componente)
        C-->>P: Valor, página, trecho e endereço
        P->>F: Baixa o PDF
        P->>P: Procura o trecho citado
    end
    P->>P: Calcula os quatro mapas
    P->>C: 4. Decisão de cada ponto fora do critério
    C-->>P: Decisão, fundamentação e ação
    P->>P: Aplica as travas da decisão
```

O texto das perguntas está em `analisador/analise.py` (`_CONSUMO`, `_REVISAO`, `_DECISAO`, `_TRADUCAO`).

## O que é enviado

| Pergunta | Enviado |
|---|---|
| Circuito, revisão e decisão | Referência, valor, encapsulamento, descrição e pinos de cada componente, com a rede de cada pino; tensões, larguras mínimas e resultados |
| Conversa | Os mesmos dados, os resultados e as últimas mensagens |
| Datasheet na internet | **Só o código e o encapsulamento do componente** |
| Datasheet de PDF escolhido | O código e as páginas do PDF com os limites |
| Tradução | Os textos que o próprio Claude escreveu |

**Não é enviado:** o arquivo da placa, as coordenadas e o desenho das trilhas.

> A lista de componentes e ligações descreve o circuito. Em projeto sigiloso, confira antes se a empresa permite enviar esses dados à Anthropic.

## Travas

O programa inicia o Claude Code sempre com estas restrições:

| Opção | Efeito |
|---|---|
| `--tools ""` | Sem ferramentas: não lê arquivo, não roda comando e não acessa a internet |
| `--tools "WebSearch,WebFetch"` | Só na busca de datasheet |
| `--strict-mcp-config` | Ignora servidores MCP configurados no computador |
| `--setting-sources ""` | Ignora as configurações da pessoa e do projeto |
| `--no-session-persistence` | Não grava a conversa |
| Pasta de trabalho vazia | Não há arquivo por perto |

- A lista da placa entra pela entrada padrão, nunca pela linha de comando.
- Se a versão instalada não tiver alguma dessas opções, a IA não liga.
- O texto da placa é tratado como dado: o nome de um componente com cara de instrução não vira ordem.

**A IA não altera a placa.** Ela não recebe o arquivo nem ferramenta de escrita, e o programa não tem função que grave no arquivo da placa. `test_nunca_altera_a_placa` confere.

## Datasheet: conferido no PDF

O valor citado só entra sozinho no cálculo quando:

1. o endereço é `https` e público (um endereço da rede local é recusado);
2. o arquivo baixado é um PDF de até 40 MB;
3. o trecho citado existe no texto do documento; e
4. o número está dentro do trecho.

Se falhar, a análise fica com a estimativa, marcada como tal.

## O que o programa não aceita

A decisão do Claude passa por uma conferência. O que não se sustenta vira **Ensaio**:

| Resposta | Resultado |
|---|---|
| Aceito ou Recomendação sem fundamentação suficiente | Ensaio |
| Aceito em ponto com limite ultrapassado por valor estimado | Ensaio |
| Descartar uma medida do programa | Ensaio. Só os achados da própria revisão podem ser descartados |
| Ponto sem resposta | Ensaio |
| Componente ou rede que não existe na placa | Ignorado |
| Número fora de faixa possível | Ignorado |
| Tradução que muda um número | Recusada; fica o texto original |

Limite de norma ou de datasheet ultrapassado com valor confirmado nem chega ao Claude: é Corrigir.

## Dois modelos, duas opiniões

Modelos diferentes podem discordar. Para decidir, procure a prova e não o texto mais convincente:

1. **Datasheet:** a página e o trecho que sustentam a afirmação.
2. **Placa:** a ligação ou a medida existe mesmo?
3. **Bancada:** ruído, queda e temperatura se medem.

## Prints e testes sem gastar o plano

`tools/exemplo/claude_de_exemplo.py` responde no lugar do Claude com textos escritos à mão. É usado em `tools/prints.py`. Os textos dos prints desta documentação vêm dali.
