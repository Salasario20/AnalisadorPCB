# Avisos de terceiros

O código do Analisador de PCB é GPL-3.0 ou mais novo. Estas peças de terceiros continuam com a licença de cada uma.

## No repositório

| Peça | Onde | Licença |
|---|---|---|
| [three.js](https://threejs.org) | Dentro de `analisador/web/app.js` | MIT. Texto em `analisador/web/LICENCA-three.txt` |
| [occt-import-js](https://github.com/kovacsv/occt-import-js) e [Open CASCADE](https://dev.opencascade.org) | `analisador/web/occt-import-js.*` | LGPL-2.1, a segunda com exceção. Texto em `analisador/web/occt-import-js.LICENCA.txt` |
| [Inter](https://rsms.me/inter/) | `analisador/web/fontes/` | SIL OFL 1.1. Texto em `analisador/web/fontes/OFL.txt` |
| Letras Hershey, via [Hershey-Fonts](https://pypi.org/project/Hershey-Fonts/) | `analisador/letras.json` | MIT. Texto em `analisador/LICENCA-letras.txt` |

## Instaladas pelo pip e levadas pelo instalador

| Biblioteca | Uso | Licença |
|---|---|---|
| Python | Linguagem | PSF |
| PySide6 e Qt, com Qt WebEngine (Chromium) | Janela e tela | LGPL-3.0; o Chromium reúne licenças próprias |
| shapely e GEOS | Geometria | BSD e LGPL-2.1 |
| numpy | Vetores | BSD |
| Pillow | Imagens dos mapas | MIT-CMU |
| reportlab | PDF | BSD |
| pypdf | Leitura de datasheets | BSD |
| olefile | Leitura do Altium | BSD |

## Só no instalador

**Modelos 3D do KiCad** (`analisador/pecas3d.zip`): bibliotecas do KiCad, © KiCad Community e autores, CC-BY-SA 4.0 com a exceção do KiCad, convertidas de STEP para o formato da tela. Alguns modelos têm licença própria, listada em `LICENCAS-KICAD.txt`, dentro do arquivo.

## Usado, mas não distribuído

**Claude Code**, da Anthropic, é instalado e conectado pela própria pessoa e segue os termos da Anthropic.

## Prints de placas públicas

As imagens de [docs/placas-publicas.md](docs/placas-publicas.md) mostram projetos de hardware aberto. O nome, o autor e a licença de cada um estão na própria página. Os arquivos das placas não fazem parte deste repositório.
