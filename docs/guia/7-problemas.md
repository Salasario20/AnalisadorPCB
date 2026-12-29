# 7. Problemas e soluções

[Índice](../README.md) · Anterior: [Configurações](6-configuracoes.md) · Próximo: [Esquema ao lado da placa](8-esquema.md)

## Claude

| Situação | O que fazer |
|---|---|
| Limite de uso atingido | A mensagem mostra a conta conectada e, quando informado, o horário de renovação. Confira se é a conta certa, use **Trocar de conta**, escolha outro modelo ou aguarde e selecione **Tentar novamente**. As etapas concluídas não se repetem |
| A conta certa tem saldo, mas aparece limite | O Claude Code pode estar em outra conta que não a do navegador. Use **Trocar de conta** |
| Modelo não disponível | A conta não tem acesso a esse modelo. Escolha outro |
| Versão antiga do Claude Code | Selecione **Atualizar o Claude Code**. O programa exige as opções de segurança descritas em [Travas](../claude.md#travas) |
| Sessão expirada | Conecte a conta novamente |

**Trocar de conta** também muda a conta usada pelo Claude Code no terminal e no VS Code.

## Arquivo da placa

| Situação | O que fazer |
|---|---|
| Gerber recusado | Abra o arquivo original ou exporte em ODB++ ou IPC-2581 |
| Caminho de retorno interrompido em toda a placa | No KiCad, preencha as zonas (tecla B) e salve |
| Componente identificado incorretamente | Preencha o campo Valor com o código do fabricante e salve |
| Eagle antigo, KiCad antigo | Abra no programa atual, salve de novo e tente outra vez |
| Aviso de painel | O arquivo tem várias cópias da placa. Abra a placa individual: o relatório fica menor, e a temperatura, correta |
| Camada ou componente ausente | Salve um exemplo reduzido e [abra um relato](https://github.com/Salasario20/AnalisadorPCB/issues) |

## Esquema

| Situação | O que fazer |
|---|---|
| Não abriu sozinho | Selecione **Esquema** na barra superior e depois **Abrir esquema** |
| "Não corresponde a esta placa" | O arquivo é de outro projeto ou de outra revisão |
| KiCad 5 ou Altium em ASCII | Abra no programa atual e salve no formato novo |
| Linha amarela de diferenças | Atualize a placa a partir do esquema no programa de projeto |

## Imagem

| Situação | O que fazer |
|---|---|
| 3D em pedaços, faixas ou piscando | Altere o **Modo de vídeo** e reabra o programa |
| 3D indisponível | Atualize o driver de vídeo. O resultado e o relatório não são afetados |
| Texto pequeno ou grande | Ajuste a **Escala da interface** |

## Instalação

| Situação | O que fazer |
|---|---|
| "A biblioteca de cálculo não abriu" | O antivírus pode ter bloqueado o `nucleo.dll`. Libere o arquivo ou instale novamente |
| O programa não abre | Veja `%APPDATA%\AnalisadorPCB\registro.txt`, que guarda o último erro. O da abertura anterior fica em `registro-anterior.txt` |

## Ao relatar um defeito

Use a página de [relatos](https://github.com/Salasario20/AnalisadorPCB/issues) e envie o `registro.txt`, a versão do programa e o formato da placa. O registro pode conter o nome e o caminho do arquivo: confira antes de publicar.
