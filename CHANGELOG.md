# Histórico de versões

O que mudou em cada versão, da mais nova para a mais antiga. Este arquivo é o registro oficial do histórico do projeto.

## Próxima versão

- O aviso de componentes sem modelo 3D acompanha a troca de idioma.

## 0.10.1 — 28/12/2026

- **Tela preta ao arrastar a divisória:** o 3D é redesenhado no mesmo quadro em que muda de tamanho. Antes, cada passo mostrava um quadro vazio.
- O esquema é desenhado pelo processador e não disputa mais a placa de vídeo com o 3D.
- **Modo de vídeo:** uma abertura interrompida não troca mais OpenGL por Direct3D para sempre. A troca só é definitiva na segunda falha seguida ou quando escolhida nas configurações. Quem estava em Direct3D volta a tentar OpenGL uma vez.
- **Barra da esquerda:** os dados da placa e as condições continuam na tela com o esquema aberto. O botão **‹** recolhe a barra.
- O registro da abertura anterior fica guardado em `registro-anterior.txt`.

## 0.10.0 — 28/12/2026

- **Esquema ao lado da placa.** O esquema abre junto com o 3D, e o que é clicado em um aparece no outro: componente, ligação, item da lista ou cartão de mapa. Lê KiCad 6 em diante, Altium e Eagle 6 em diante, com várias folhas e folhas repetidas. Também só leitura. Veja [Esquema ao lado da placa](docs/guia/8-esquema.md).
- Aviso quando o esquema e a placa estão diferentes: componente que só existe em um deles ou pino em rede trocada.
- O esquema é recarregado quando é salvo no programa de projeto, e é encontrado também dentro de um `.zip` do projeto.
- Ao selecionar uma rede pelo esquema ou pela lista, a câmera do 3D vai até ela quando está fora da tela.

## 0.9.4 — 28/12/2026

- Licença GPL-3.0 ou mais nova, com o texto e os avisos de terceiros dentro do instalador.
- Documentação completa no repositório, com prints tirados por `tools/prints.py` e um PDF de exemplo.
- `tools/compilar_nucleo.py`: compila o cálculo em Rust no Windows, no Linux ou no macOS com um comando.

## 0.9.3 — 28/12/2026

Correções encontradas ao rodar 193 arquivos de placas públicas. Detalhes em [Placas públicas testadas](docs/placas-publicas.md).

- **LEDs em série:** o consumo considera todos os LEDs e resistores do caminho. Antes, uma barra de 24 V contava só um LED, e o resistor aparecia a 548 °C.
- **KiCad 11:** lê o novo bloco de posição dos componentes (`transform`).
- **KiCad antigo:** aceita camadas com nome personalizado e soma a borda das malhas gravadas no formato anterior a 2025.
- **Alarmes falsos:** conector chamado X1 não é mais cristal, rede de sinal com tensão no nome não é mais alimentação, ponto de teste não é mais conector, e nó de comutação ligado por indutor não é mais alimentação.
- **Itens repetidos:** mais de 8 redes comuns com interrupção do GND viram um item só, com o pior caso.
- Placa sem GND e recorte vazio não interrompem mais o cálculo. Aviso quando o arquivo é um painel.

## 0.9.2 — 28/12/2026

- **Recomendação:** nova situação, para melhoria que não impede a fabricação. Não muda o parecer e sai em seção própria no PDF. *Corrigir* fica reservado ao que impede a fabricação.
- **Queda do LED:** uma faixa só por cor, usada nos mapas e informada ao Claude.
- Ao abrir uma placa analisada na versão anterior, só a conclusão dos pontos é refeita.

## 0.9.1 — 28/12/2026

- Giro automático da placa na taxa do monitor. Estava limitado a cerca de 20 quadros por segundo.
- A câmera contorna a placa no fim da análise, em vez de passar em linha reta por ela.
- Os processos do Claude rodam com prioridade menor que a da janela.

## 0.9.0 — 28/12/2026

- **Inglês e alemão** na tela, no relatório, no manual e no instalador. Os textos do Claude são traduzidos sem refazer a análise.
- **Escala da interface**, de 60 % a 200 %.
- **Modelo do Claude** escolhido na entrada e na barra superior, com o programa em uso.

## 0.8.0 — 28/12/2026

- **Cálculo pesado em Rust:** a placa de exemplo passou de 2,1 s para 0,6 s, e uma placa com 58 mil trilhas, de 51 s para 15 s.
- **Correção de cálculo:** a resistência de trilha inclinada saía de 13 % a 124 % acima do valor real. O erro máximo nos testes passou a 3,5 %.

## 0.7.3 — 28/12/2026

- Removido o modo de vídeo que deixava uma cópia parada do programa na área de trabalho.
- OpenGL como padrão, com passagem automática para Direct3D se a janela ficar vazia.

## 0.7.2 — 28/12/2026

- Escolha do modelo do Claude: Opus, Sonnet ou Fable. O relatório registra qual modelo respondeu.

## 0.7.1 — 28/12/2026

- Primeira tentativa de correção da imagem 3D em pedaços no Windows (substituída na 0.7.3).
- Análise feita por versão antiga é refeita.

## 0.7.0 — 28/12/2026

- **Análise obrigatória:** o resultado só aparece com todos os pontos concluídos, com tempo previsto na tela.
- **Situações definitivas:** Corrigir, Ensaio, Aceito e Conforme no lugar de pontos em aberto.
- **Relatório formal**, com parecer, responsável, plano de ensaios, premissas e métodos.
- Linguagem técnica em todo o programa.

## 0.6.0 — 28/12/2026

- Leitura direta de **Altium, Eagle, Fusion e ODB++**. Allegro, PADS, P-CAD e CADSTAR pelo KiCad 10.
- O Claude estuda o circuito e o consumo ao abrir a placa.

## 0.5.0 — 27/12/2026

- **Mapas** térmico, de laços, de impedância e de queda de tensão.
- **Modelos 3D do KiCad** dentro do programa.

## 0.4.0 — 27/12/2026

- Instalação e login do Claude Code pelo próprio programa, em janela de terminal visível.

## 0.3.0 — 27/12/2026

- Leitura direta do `.kicad_pcb`, sem depender do KiCad, e suporte a placas grandes.

## 0.2.0 — 27/12/2026

- Abre o `.kicad_pcb`, busca datasheets, sugere as tensões pelo nome da rede e atualiza quando a placa é salva.

## 0.1.1 — 27/12/2026

- Estima sozinho a corrente de cada rede.

## 0.1.0 — 27/12/2026

- Primeira versão: leitura de IPC-2581, placa em 3D, verificações, PDF e perguntas ao Claude sem ferramentas.
