# Traduções

[Índice](README.md)

Português, inglês e alemão. O texto em português é a chave do catálogo: `analisador/idiomas/en.json` e `de.json`.

| Inglês | Alemão |
|---|---|
| ![Tela em inglês](img/38-idioma-en.jpg) | ![Tela em alemão](img/39-idioma-de.jpg) |

## Texto novo

No Python:

```python
T("Até {0} mm", num(x))
```

Na tela:

```js
tr`Análise concluída em ${x}`
```

O texto fixo do `index.html` é traduzido sozinho. Depois:

```bash
python tools/textos.py
```

O comando lista o que falta em cada catálogo e o que sobrou sem uso. O teste não passa enquanto faltar.

## Regras

- **Valor e título com número:** monte com `T`, `num` ou `+`. Uma f-string comum perde a versão em português.
- **Comparação no código:** use `pt(texto)`, que devolve sempre o português.
- **Mesmas lacunas:** a tradução tem de ter os mesmos `{0}`, `{1}` do original.

## Por que o texto guarda o português

`T` devolve um `Texto`: uma string no idioma atual que carrega a versão em português em `.pt`. A [identidade de cada ponto](arquitetura.md#identidade-dos-pontos) usa essa versão. Assim, uma decisão tomada em alemão continua valendo em inglês.

## Números e datas

| | Português | Inglês | Alemão |
|---|---|---|---|
| Número | 3,3 | 3.3 | 3,3 |
| Data | 28/12/2026 | 2026-12-28 | 28.12.2026 |

## Textos do Claude

A análise guarda o idioma em que foi feita. Em outro idioma, o programa pede ao Claude só a tradução e a guarda. A tradução que muda algum número é recusada, e o original permanece.

## Idioma novo

1. `analisador/idiomas/xx.json`, com todas as chaves.
2. Uma linha em `IDIOMAS`, `DA_IA` e `HTML`, em `idioma.py`.
3. Uma linha em `IDIOMAS`, em `web/fonte/app.js`, e `tools/tela.sh`.
4. `docs/manual.xx.html` e a entrada dele em `tools/manual.py`.
5. O idioma em `tools/instalador.nsi`.
