# Cálculo em Rust

[Índice](README.md)

O Python cuida das regras, dos textos e da ordem das etapas. O que percorre milhões de números fica em `nativo/`, em Rust, sem nenhuma dependência externa.

## O que está em Rust

| Arquivo | O que calcula |
|---|---|
| `grade.rs` | Área exata de cobre em cada célula e em cada divisa entre células, sem amostragem |
| `rede.rs` | Rede de condutâncias, térmica ou elétrica: gradiente conjugado com Cholesky incompleto, IC(0) |
| `chao.rs` | Distância de um ponto ao GND, com índice em quadrados de 1 mm, e caminho de retorno (Dijkstra) |
| `arvore.rs` | Texto do KiCad para JSON |
| `lib.rs` | Interface C |

A união de polígonos do cobre usa o GEOS, em C++, pela biblioteca shapely.

## O ganho

Tempo total de abrir e calcular os quatro mapas, no mesmo computador de 2 núcleos:

| Placa | Antes (0.7.3) | Com Rust (0.8.0) |
|---|---|---|
| Placa de exemplo (301 trilhas) | 2,1 s | 0,6 s |
| issue3812, dos testes do KiCad | 20,0 s | 3,8 s |
| issue8909, dos testes do KiCad | 16,1 s | 2,8 s |
| vme-wren (46 mil trilhas) | 25,4 s | 13,8 s |
| k410t-devboard (58 mil trilhas) | 51,1 s | 15,3 s |

Parte do ganho vem do uso de vários núcleos, e não só da linguagem.

## Interface

Funções C chamadas por `ctypes`, em `analisador/nucleo.py`:

| Função | Entrada | Saída |
|---|---|---|
| `resolver` | Ligações entre nós, diagonal e fonte | Temperatura ou tensão em cada nó |
| `alcance` | Ligações e nós de partida | Nós que têm ligação com a origem |
| `cobertura` | Polígonos e grade | Fração coberta de cada célula |
| `divisas` | Polígonos e grade | Fração de cobre em cada divisa |
| `chao_novo`, `chao_fim`, `chao_distancia` | GND de uma camada | Distância até o cobre |
| `volta` | GND das camadas e o caminho de ida | Caminho de retorno |
| `arvore`, `texto_fim` | Texto do KiCad | JSON |

Regras da interface:

- Quem chama é dono dos vetores e informa os tamanhos. O Rust não guarda ponteiro de fora.
- Só `chao_novo` e `arvore` devolvem memória do Rust, com função própria para liberar.
- Um pânico do Rust não atravessa a interface: vira código de erro.

## Por que a divisa, e não a área

A primeira versão usava a fração de **área** de cobre da célula como condutância. Em trilha horizontal o resultado é certo. Em trilha inclinada, as células da borda ficam meio cheias e a trilha vira uma escada: a resistência saía de 13 % a 124 % maior.

A corrente que passa de uma célula para a vizinha cruza a **divisa** entre elas. Em campo uniforme, essa corrente é proporcional ao cobre que está sobre a divisa. Com essa medida, o erro máximo caiu para 3,5 % em qualquer ângulo. `test_resistencia_nao_depende_da_inclinacao` garante que não volta.

## Compilar

```bash
cd nativo && cargo test --release     # testes do Rust
python tools/compilar_nucleo.py       # biblioteca para este computador
tools/nativo.sh                       # .so e .dll, a partir do Linux
```

A DLL é gerada com `x86_64-pc-windows-gnu` e não exige nada instalado no Windows.
