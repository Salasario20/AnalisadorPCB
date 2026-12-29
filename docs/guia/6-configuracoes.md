# 6. Configurações, idiomas e escala

[Índice](../README.md) · Anterior: [Relatório em PDF](5-relatorio.md) · Próximo: [Problemas e soluções](7-problemas.md)

![Janela de configurações](../img/35-configuracoes.jpg)

| Opção | Função | Quando vale |
|---|---|---|
| **Escala da interface** | Textos e botões de 60 % a 200 % | Na hora |
| **Idioma** | Português, inglês ou alemão, na tela e no relatório | Na hora |
| **Modelo do Claude** | Opus, Sonnet ou Fable | Nas próximas perguntas |
| **Modo de vídeo** | OpenGL ou Direct3D | Na próxima abertura |

O idioma e o modelo também estão na barra superior.

## Escala

Atalhos: `Ctrl` e `+`, `Ctrl` e `-`, `Ctrl` e roda do mouse. `Ctrl` e `0` volta ao normal. Em escala alta, a coluna da esquerda abre pelo botão **Placa e condições**.

![Interface em 140 %](../img/37-escala-140.jpg)

## Idioma

| Inglês | Alemão |
|---|---|
| ![Resultado em inglês](../img/38-idioma-en.jpg) | ![Resultado em alemão](../img/39-idioma-de.jpg) |

- Os textos do programa mudam na hora.
- Os textos do Claude são traduzidos em uma consulta, uma vez por idioma. A análise não é refeita.
- Decisões e aceites continuam valendo.
- A tradução que altera algum número é recusada, e o texto original permanece.
- A justificativa escrita pelo responsável fica como foi digitada.

## Modo de vídeo

**OpenGL** é o padrão. **Direct3D** serve para computador em que o OpenGL não mostra a janela ou apresenta defeito de imagem. Se a janela não aparecer com OpenGL, o programa abre com Direct3D sozinho. O motivo está em [3D e vídeo](../3d-e-video.md#imagem-em-pedaços-no-windows).

## Condições da placa

Na coluna da esquerda do resultado:

- **Temperatura ambiente:** 25 °C por padrão. Muda o mapa térmico e a junção dos reguladores.
- **Cobre:** vale o empilhamento do arquivo. A opção escolhida substitui a espessura em todas as camadas.

## Onde ficam os dados

`%APPDATA%\AnalisadorPCB` guarda os valores digitados e a análise de cada placa, as opções, os parâmetros já lidos em datasheets, a lista de recentes e os arquivos `registro.txt` e `registro-anterior.txt`. Nada disso é gravado na pasta do projeto.

Próximo: [Problemas e soluções](7-problemas.md)
