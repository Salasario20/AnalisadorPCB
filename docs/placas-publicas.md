# Placas públicas testadas

[Índice](README.md)

Em 28/12/2026 o programa foi rodado em **193 arquivos de placa** de projetos abertos do GitHub, do começo ao fim: abrir, verificar, calcular os quatro mapas e gerar o PDF.

## Resultado

| | Antes das correções | Depois (0.9.3) |
|---|---|---|
| Chegaram ao PDF | 145 | 157 |
| Recusados | 48 | 36 |
| Travaram ou passaram do tempo | 0 | 0 |
| Avisos de caminho de retorno | 1.782 | 663 |
| Avisos de cristal | 106 | 9 |

Os 36 recusados são arquivos sem trilha nem componente, ou em formato fora da lista: Allegro sem o KiCad 10, KiCad anterior ao 4 e Eagle anterior ao 6. Todos com o motivo explicado.

Boa parte da queda nos avisos de retorno vem de **agrupar** avisos repetidos da mesma placa, e não de deixar de avaliar.

**O arquivo original ficou idêntico em todos os casos.** O teste confere pelo SHA-1.

### De onde vieram

154 arquivos do KiCad, 36 do Eagle e 3 do Altium. Cerca de 80 são demonstrações e arquivos de teste do próprio KiCad, alguns feitos de propósito para causar problema. Os outros são de projetos reais, com várias revisões da mesma placa em alguns casos.

## O que esse teste prova, e o que não prova

**Prova** que a leitura, as contas e o PDF aguentam placas variadas, e que o arquivo não é alterado.

**Não prova** que cada resultado está certo:

- As respostas do Claude foram simuladas, para não consumir plano. A qualidade da análise não foi medida.
- Os resultados estranhos foram investigados. Os demais não foram conferidos um a um.
- Nada foi comparado com medição em bancada.

## Defeitos encontrados e corrigidos

| Sintoma | Causa | Correção |
|---|---|---|
| Resistor a 548 °C em uma barra de LED | O cálculo via um LED só no caminho; havia vários em série | Segue o caminho inteiro. O resistor passou a 126 °C, com 0,44 W em um componente de 0,5 W |
| Arquivo do KiCad 11 recusado | Posição do componente em bloco novo | Leitura do `transform` |
| "Não tem camada de cobre" | Camadas com nome dado pela pessoa | Usa o número da camada |
| Cobre menor que o real em arquivo antigo | Borda da malha gravada à parte | Soma a largura do traço |
| Cristal com 28 mm de trilha até a USB | Conector com referência X3 | Reconhece conector pelo encapsulamento e pelos pinos |
| "Nenhum capacitor" em `I2C0_SCL_1V8` | Tensão no nome da rede de sinal | Não é mais alimentação |
| "Nenhum capacitor" em nó de comutação | O outro lado do indutor era tratado como alimentação | Reconhece o nó |
| 70 conectores sem ESD em uma placa | Ponto de teste com nome de conector | Contato único com sinal é ponto de teste |
| Erro no cálculo em placa sem GND | Recorte vazio | Tratado |

Cada um virou um teste automático em `testes/test_tudo.py`.

## Galeria

O 3D, as distâncias e as impedâncias são calculados pelo programa a partir do arquivo público.

### HackRF One

Rádio definido por software. KiCad, 421 componentes.

![HackRF One em 3D](img/galeria/hackrf-one.jpg)

| Distância até o GND de retorno | Impedância |
|---|---|
| ![Retorno da HackRF One](img/galeria/hackrf-one-loop.jpg) | ![Impedância da HackRF One](img/galeria/hackrf-one-impedancia.jpg) |

### Jetson Nano Baseboard

Placa base para módulo NVIDIA Jetson, da Antmicro. KiCad, 390 componentes.

![Jetson Nano Baseboard em 3D](img/galeria/jetson-nano-baseboard.jpg)

| Distância até o GND de retorno | Impedância |
|---|---|
| ![Retorno da Jetson Nano Baseboard](img/galeria/jetson-nano-baseboard-loop.jpg) | ![Impedância da Jetson Nano Baseboard](img/galeria/jetson-nano-baseboard-impedancia.jpg) |

### ODrive

Controlador de motores. Altium, 217 componentes.

![ODrive em 3D](img/galeria/odrive.jpg)

| Distância até o GND de retorno | Impedância |
|---|---|
| ![Retorno da ODrive](img/galeria/odrive-loop.jpg) | ![Impedância da ODrive](img/galeria/odrive-impedancia.jpg) |

### bitaxe Gamma

Minerador de Bitcoin. KiCad, 146 componentes.

![bitaxe Gamma em 3D](img/galeria/bitaxe-gamma.jpg)

| Distância até o GND de retorno | Impedância |
|---|---|
| ![Retorno da bitaxe Gamma](img/galeria/bitaxe-gamma-loop.jpg) | ![Impedância da bitaxe Gamma](img/galeria/bitaxe-gamma-impedancia.jpg) |

### moteus-c1

Controlador de motor brushless. KiCad, 125 componentes.

![moteus-c1 em 3D](img/galeria/moteus-c1.jpg)

| Distância até o GND de retorno | Impedância |
|---|---|
| ![Retorno da moteus-c1](img/galeria/moteus-c1-loop.jpg) | ![Impedância da moteus-c1](img/galeria/moteus-c1-impedancia.jpg) |

### Feather M4 Express

Placa de desenvolvimento da Adafruit. Eagle, 46 componentes. O GND vem só com o contorno, e o programa calcula o preenchimento.

![Feather M4 Express em 3D](img/galeria/feather-m4.jpg)

| Distância até o GND de retorno | Impedância |
|---|---|
| ![Retorno da Feather M4](img/galeria/feather-m4-loop.jpg) | ![Impedância da Feather M4](img/galeria/feather-m4-impedancia.jpg) |

### Daylight Matchstick

Barra de iluminação de 24 V para impressora 3D, do projeto Voron. KiCad, 21 componentes. Foi a placa que revelou o erro dos LEDs em série.

![Daylight Matchstick em 3D](img/galeria/daylight-matchstick.jpg)

![Mapa térmico da Daylight Matchstick](img/galeria/daylight-matchstick-calor.jpg)

O mapa chega a 137 °C. É o pior caso: a menor queda de tensão da faixa em todos os LEDs, ar parado e nenhum contato térmico. O LED do arquivo não informa a cor, e por isso o programa usa a faixa larga. Fixada em um perfil de alumínio, a barra opera mais fria.

## Créditos

Os projetos são dos respectivos autores e seguem a licença de cada um. As imagens acima mostram esses projetos. Os arquivos das placas não estão neste repositório.

| Projeto | Autor | Repositório | Licença |
|---|---|---|---|
| HackRF One | Great Scott Gadgets | [greatscottgadgets/hackrf](https://github.com/greatscottgadgets/hackrf) | GPL-2.0 |
| Jetson Nano Baseboard | Antmicro | [antmicro/jetson-nano-baseboard](https://github.com/antmicro/jetson-nano-baseboard) | Apache-2.0 |
| ODrive | Oskar Weigl e ODrive Robotics | [odriverobotics/ODriveHardware](https://github.com/odriverobotics/ODriveHardware) | MIT |
| bitaxe Gamma | bitaxeorg | [bitaxeorg/bitaxeGamma](https://github.com/bitaxeorg/bitaxeGamma) | CERN-OHL-S-2.0 |
| moteus-c1 | mjbots Robotic Systems | [mjbots/moteus](https://github.com/mjbots/moteus) | Apache-2.0 |
| Feather M4 Express | Adafruit Industries | [adafruit/Adafruit-Feather-M4-Express-PCB](https://github.com/adafruit/Adafruit-Feather-M4-Express-PCB) | CC BY-SA 3.0 |
| Daylight Matchstick | Voron Design | [VoronDesign/Voron-Hardware](https://github.com/VoronDesign/Voron-Hardware) | GPL-3.0 |

Este projeto não tem vínculo com nenhum deles.

## Repetir

```bash
python tools/lote.py placa.kicad_pcb saida.json      # uma placa
python tools/prints.py --galeria PASTA               # imagens
```
