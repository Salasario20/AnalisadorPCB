# Limitações

[Índice](README.md)

O que o resultado **não** garante. Leia antes de assinar um relatório.

## Do método

- **Não é simulador de campo.** Os mapas usam equações e malhas, com as hipóteses descritas em [Métodos](metodos.md).
- **EMC:** o campo calculado é uma ordem de grandeza por laço. Cabos, gabinete, harmônicas e modo comum não entram. Conformidade depende de ensaio em laboratório.
- **Temperatura:** sem gabinete, sem ventilação e em regime permanente. Dentro de uma caixa fechada a placa esquenta mais.
- **Impedância:** 10 a 15 % de tolerância típica. USB avaliada como Full Speed.
- **Consumo:** soma dos máximos. Pico de partida, transitório e carga externa não entram.
- **Queda de tensão:** só no caminho de ida e com o cobre a 20 °C.

## Dos critérios

- Vários limites são **boa prática do programa**, sem norma. O relatório os identifica.
- A classe do sinal vem do nome da rede e dos componentes ligados. Um sinal rápido com nome genérico pode ser tratado como comum.
- O tipo do componente vem do valor, da referência e do encapsulamento. Um código interno pode ser classificado errado.

## Da análise do Claude

- Pode errar. Pode deixar de apontar um problema real, apontar um que não existe ou justificar mal um aceite.
- Duas análises da mesma placa podem ter textos e decisões diferentes, principalmente com modelos diferentes.
- O programa impede algumas saídas fáceis (veja [as travas da decisão](claude.md#o-que-o-programa-não-aceita)), mas não verifica se o raciocínio está certo.
- **O responsável técnico deve ler cada justificativa.**

## Do esquema

- É um leitor, não um editor. A aparência é próxima da original, mas não idêntica: a letra é outra, e imagens do Altium e do Eagle não aparecem.
- Esquema do KiCad 5 ou mais antigo (`.sch` começando com `EESchema`) não é lido. Abrir e salvar no KiCad atual resolve.
- Clicar em um barramento não seleciona nada: ele reúne várias redes. As etiquetas de cada sinal funcionam.
- O Claude não recebe o esquema. Ele continua analisando as ligações lidas da placa.

## Dos testes feitos

- As contas foram conferidas contra soluções conhecidas. **Não foram comparadas com medição em bancada**, como termografia, TDR ou analisador de espectro.
- Os 193 arquivos públicos foram rodados com respostas simuladas do Claude. Os resultados estranhos foram investigados; os demais não foram conferidos um a um.
- Em uso real no Windows, o programa foi usado até agora em um computador com placa NVIDIA.
- A tradução automática dos textos do Claude foi testada com respostas simuladas.

## O que o programa não substitui

O DRC do programa de projeto, a revisão por outra pessoa, a medição no protótipo e os ensaios de certificação.
