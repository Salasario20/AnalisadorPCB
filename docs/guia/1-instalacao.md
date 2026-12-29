# 1. Instalação e conexão do Claude

[Índice](../README.md) · Próximo: [Abrir a placa e analisar](2-analise.md)

## Requisitos

| Item | Necessário |
|---|---|
| Sistema | Windows 10 ou 11, 64 bits |
| Conta | Claude com acesso ao Claude Code: plano pago ou conta da API |
| Internet | Para conectar a conta, analisar e buscar datasheets |
| KiCad 10 | Só para abrir Allegro, PADS, P-CAD ou CADSTAR |

O programa não cobra nada e não tem servidor próprio. A análise usa o plano da conta conectada.

## Instalar

1. Baixe o `AnalisadorPCB-Setup-X.Y.Z.zip` da [versão mais nova](https://github.com/Salasario20/AnalisadorPCB/releases/latest) e descompacte.
2. Execute o `AnalisadorPCB-Setup-X.Y.Z.exe`. Não é necessário ser administrador.
3. Siga a instalação. O idioma acompanha o do Windows: português, inglês ou alemão.

O instalador não tem assinatura digital. O Windows pode mostrar o aviso do SmartScreen. Confira se o arquivo veio deste repositório, clique em **Mais informações** e em **Executar assim mesmo**.

Para atualizar, feche o programa e execute o instalador novo por cima. Os dados e as análises guardadas continuam.

## Conectar o Claude

Na primeira abertura, o programa verifica se o **Claude Code**, programa oficial da Anthropic, está instalado.

![Tela de entrada quando o Claude Code não está instalado](../img/01-entrada-instalar.jpg)

**Instalar o Claude Code e conectar** abre uma janela de terminal visível, que roda o instalador oficial. No fim, o navegador abre a página de login da Anthropic.

Se o Claude Code já existe, mas sem conta, aparecem duas formas de entrar:

![Tela de entrada com o Claude Code instalado e sem conta](../img/02-entrada-login.jpg)

| Botão | Quando usar |
|---|---|
| **Conectar conta do Claude** | Plano por assinatura |
| **Conectar conta da API** | Cobrança por uso, pela conta de desenvolvedor |

O programa percebe a conexão sozinho. O login fica guardado pelo Claude Code e não se repete.

![Conta conectada, com o botão para testar](../img/03-entrada-conectado.jpg)

> **A senha não passa pelo programa.** O login acontece na página da Anthropic, e o Analisador só pergunta ao Claude Code se há conta conectada. O que é enviado ao Claude está em [O Claude no programa](../claude.md#o-que-é-enviado).

## Escolher o modelo

| Modelo | Indicação |
|---|---|
| **Opus** | Recomendado. Equilíbrio entre rigor e consumo do plano |
| **Sonnet** | Menor consumo do plano. Placas simples |
| **Fable** | Maior capacidade de análise e maior consumo do plano |

O programa pede a família do modelo, e o Claude Code usa a versão mais nova disponível na conta. A escolha pode mudar a qualquer momento na barra superior e vale para as próximas perguntas.

Próximo: [Abrir a placa e analisar](2-analise.md)
