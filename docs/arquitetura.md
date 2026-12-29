# Arquitetura

[Índice](README.md)

## Visão geral

```mermaid
flowchart TD
    subgraph Entrada
        K[KiCad] & A[Altium] & E[Eagle, Fusion] & O[ODB++] & I[IPC-2581]
    end
    K & A & E & O & I --> AB[abrir.py]
    AB --> PL[(Placa<br>modelo.py)]
    PL --> GE[Geometria<br>geometria.py]
    PL --> CA[Catálogo<br>pecas.py]
    GE & CA --> CH[Verificações<br>checagens.py]
    GE & CA --> MA[Mapas<br>mapas.py]
    GE & MA <--> RU[[Rust<br>nativo/]]
    CH & MA --> SE[Sessão<br>sessao.py]
    SE <--> AN[Perguntas<br>analise.py]
    AN <--> IA[Claude Code travado<br>ia.py]
    SE --> RE[PDF<br>relatorio.py]
    SE <--> JA[Janela e ponte<br>janela.py]
    JA <--> WE[Tela<br>web/fonte]
```

Três decisões explicam o resto:

1. **Todo formato vira a mesma `Placa`.** As regras e os mapas não sabem se o arquivo veio do KiCad ou do Altium.
2. **A placa é só leitura.** Nenhum módulo tem função de gravar no arquivo de origem.
3. **O programa mede, o Claude julga.** A resposta da IA nunca entra direto: passa por conferência.

## Módulos

| Arquivo | Responsabilidade |
|---|---|
| `main.py` | Entrada do programa e `--autoteste` |
| `abrir.py` | Descobre o tipo do arquivo pelo conteúdo e chama o leitor |
| `kicad_pcb.py`, `altium.py`, `eagle.py`, `odb.py`, `ipc2581.py` | Leitores. Todos devolvem uma `Placa` |
| `esquema.py`, `esquema_outros.py` | Leitores de esquema (KiCad; Altium e Eagle) e o cruzamento com a placa |
| `malhas.py` | Preenche malha que só veio com o contorno; descobre a rede de plano sem nome |
| `modelo.py` | `Placa`, `Camada`, `Trilha`, `Pad`, `Malha`, `Furo` e `Peca` |
| `geometria.py` | Cobre por camada e rede, caminho entre pads, trechos sem GND |
| `pecas.py` | Tipo de cada componente, redes de alimentação, valores (`4u7`, `10k`) e `DATASHEETS` |
| `checagens.py` | As regras, o consumo por rede (`Contexto`) e a passagem de regra para situação |
| `pendencias.py` | Que dados faltam, para escolher os datasheets |
| `mapas.py` | Térmico, laços, impedância e queda de tensão |
| `nucleo.py` | Ponte `ctypes` com a biblioteca em Rust |
| `analise.py` | As perguntas ao Claude e a conferência das respostas |
| `ia.py` | Localiza, instala, conecta e chama o Claude Code; lê datasheets |
| `sessao.py` | A placa aberta, os valores, a análise inteira e o que fica guardado |
| `cena.py`, `modelos.py` | Formas e modelos para o 3D |
| `relatorio.py` | PDF |
| `idioma.py`, `idiomas/*.json` | Textos, números e datas em três idiomas |
| `janela.py` | Janela Qt e a ponte com a tela |
| `web/fonte/` | A tela: `app.js` (interface), `palco.js` (3D), `esquema.js` (esquema), `malha.js` e `leitor.js` (modelos) |

`sessao.py` não depende da janela. Os testes e o `tools/lote.py` usam o programa inteiro sem abrir tela.

## A placa

Medidas em milímetros, com Y para cima. Um leitor que recebe Y para baixo inverte na entrada.

```python
Placa(nome, caminho, camadas, espessura, contorno, trilhas, pads, malhas, furos, pecas, serigrafia, ...)
Trilha(camada, rede, x1, y1, x2, y2, largura)
Pad(camada, rede, x, y, contorno, peca, pino)        # via é um pad sem componente
Peca(ref, valor, encapsulamento, ..., pinos={"1": "GND"}, montada=True)
```

Arcos e formas chegam já convertidos em segmentos e polígonos. Referência repetida, comum em painel, vira `U1#2`.

## O esquema

Os leitores de esquema devolvem folhas com desenho pronto e uma estrutura de união dos pontos que se tocam. O cruzamento com a placa **não usa o nome das redes**, que cada programa forma de um jeito:

1. Fios, junções, etiquetas e pinos que se tocam formam um grupo. Etiquetas globais, hierárquicas, portas e símbolos de energia juntam grupos de folhas diferentes.
2. Cada pino do grupo é procurado na placa pelo componente e pelo número.
3. A rede do grupo é a da maioria dos pinos. Os pinos que discordam viram aviso de diferença.
4. Só um grupo sem nenhum pino usa o nome.

No Altium, o componente é encontrado pelo código que a placa guarda (`SOURCEUNIQUEID`). Ele inclui o caminho das folhas, e por isso cada canal repetido vira uma folha própria.

A tela desenha em canvas e só devolve o que foi clicado: `{peca}`, `{rede}` ou `{folha}`. O destaque passa sempre por `destacar()`, em `app.js`, que avisa o 3D e o esquema.

## A sequência da análise

```mermaid
sequenceDiagram
    actor P as Pessoa
    participant T as Tela
    participant S as Sessão
    participant C as Claude
    P->>T: Abre a placa
    T->>S: abrir
    S-->>T: Formas para o 3D
    T->>S: ia_analisar
    S->>C: Circuito e consumo
    C-->>S: Resposta conferida
    Note over S: Recalcula as regras
    par
        S->>C: Revisão
    and
        S->>C: Datasheets, até 6
    end
    S->>S: Quatro mapas
    S->>C: Decisão dos pontos
    S-->>T: Resultado
    P->>T: Emitir relatório
    T->>S: Fotos do 3D
    S-->>P: PDF
```

Cada etapa concluída é gravada. Se o programa fechar, a próxima abertura continua dali.

## Identidade dos pontos

Cada item tem uma `chave`: regra, título e valor medido, sempre em português.

- As decisões do Claude e os aceites são guardados pela chave.
- Se a medida muda, a chave muda, e o ponto é julgado de novo.
- Se só o idioma muda, a chave é a mesma.

A assinatura do circuito (componentes, valores, encapsulamentos e ligações) decide se a análise inteira continua valendo. Mover um componente não muda a assinatura.

## Linhas de execução

| Onde | O quê |
|---|---|
| Principal | Janela e chamadas rápidas |
| Conjunto de até 5 | Abrir placa, análise, mapas e PDF (`_Demorado`, em `janela.py`) |
| Conjunto de até 8 (`JUNTOS`) | União do cobre, GND por rede e queda de tensão. Com mais de 2 núcleos, um fica livre |
| Processos do Claude | Prioridade abaixo do normal |

As chamadas em Rust soltam a trava do Python, e por isso rodam em paralelo de verdade.

## A tela

HTML, CSS e three.js no Qt WebEngine, sem servidor e sem internet. A política de segurança da página só permite arquivos do próprio programa.

A comunicação usa um único método: `pedir(nome, argumentos)`, que chama `_m_<nome>` em `janela.py` e responde por sinal. A tela não calcula resultado: ela mostra o que a sessão devolve.

## Dados guardados

`%APPDATA%\AnalisadorPCB` (no Linux, a pasta equivalente do usuário):

| Item | Conteúdo |
|---|---|
| `valores/` | Um arquivo por placa: valores digitados, análise, decisões, aceites e traduções |
| `opcoes.json` | Idioma, escala, modelo, vídeo, responsável, empresa e ritmo medido |
| `biblioteca.json` | Parâmetros já lidos em datasheets, reaproveitados em outras placas |
| `pecas3d/` | Modelos STEP já convertidos |
| `registro.txt`, `registro-anterior.txt` | Saída e erros desta abertura e da anterior |
