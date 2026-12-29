# 3D e vídeo

[Índice](README.md)

O 3D usa three.js, com desenho pela placa de vídeo. O código está em `analisador/web/fonte/palco.js`.

| De cima | Item em destaque |
|---|---|
| ![Vista de cima](img/30-vista-cima.jpg) | ![Trilha destacada](img/08-item-corrigir.jpg) |

## O que é desenhado

`cena.py` transforma a placa em formas simples: contorno com furos, cobre das duas faces, máscara, serigrafia, pads e corpo dos componentes. O cobre interno só é enviado para as redes selecionadas.

A placa só é redesenhada quando algo muda. Parada, ela não consome a placa de vídeo. Se o desenho ficar pesado durante o movimento, a resolução baixa e volta ao normal quando o movimento para.

## De onde vêm os modelos

Para cada componente, nesta ordem:

1. **STEP** da pasta do projeto ou do KiCad instalado. A tela converte uma vez, com o Open CASCADE em WebAssembly, e guarda pronto.
2. **STEP dentro do arquivo**, no caso do Altium.
3. **Biblioteca do KiCad** incluída no instalador (`pecas3d.zip`).
4. **Forma simplificada**, com o tamanho tirado do contorno e dos pads.

Caminho de rede escrito dentro do arquivo da placa é ignorado: abrir uma placa não faz o programa buscar arquivo em outro computador.

### Gerar a biblioteca

O `pecas3d.zip` tem 70 MB e não fica no Git. Para refazer a partir do pacote oficial `kicad-packages3D`:

```bash
npm i occt-import-js                      # em uma pasta à parte: PASTA
python3 tools/leitor_step.py PASTA        # leitor de STEP que vai dentro da tela
NODE_PATH=PASTA/node_modules node tools/converter_pecas.mjs 3DMODELS SAIDA 0 1
python3 tools/juntar_pecas.py SAIDA analisador/pecas3d.zip COPYRIGHT
```

A licença dos modelos está em [Avisos de terceiros](../AVISOS-DE-TERCEIROS.md).

## Imagem em pedaços no Windows

Em alguns computadores com Direct3D, o Qt WebEngine mostra o quadro antes de a placa de vídeo terminar, e a imagem sai em faixas ou blocos. É um defeito conhecido do Qt (QTBUG-123181, 129721 e 137509). O programa usa duas medidas:

- **OpenGL na janela** (`QSG_RHI_BACKEND=opengl`), em `_preparar_video`.
- **Leitura de um pixel** depois de cada desenho, que obriga a placa de vídeo a terminar o quadro.

### A troca automática

Se a janela ficar vazia com OpenGL, o programa reabre com Direct3D e guarda a escolha. O arquivo `video-em-teste` existe só entre a abertura e a confirmação de que há imagem. Se ele sobrar, o programa fechou no meio, e a próxima abertura usa Direct3D só daquela vez. Na segunda falha seguida, a troca é definitiva.

Mudar o tamanho de um canvas WebGL apaga a imagem. Por isso `medir()` redesenha na hora, sem esperar o próximo quadro: sem isso, a tela pisca em preto enquanto a divisória é arrastada.

O esquema usa um canvas 2D desenhado pelo processador (`willReadFrequently`), para não disputar a placa de vídeo com o 3D.

O programa não percebe faixa ou bloco faltando, porque a janela não está vazia. Nesse caso a troca é manual, em **Configurações**.

### O que não fazer

`--disable-gpu-compositing` parece resolver, mas o Chromium passa a pintar direto na área de trabalho e deixa uma cópia parada do programa por cima de tudo. Foi o defeito das versões 0.7.1 e 0.7.2.
