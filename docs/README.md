# Documentação

[Voltar ao início do projeto](../README.md)

## Usar o programa

1. [Instalação e conexão do Claude](guia/1-instalacao.md)
2. [Abrir a placa e analisar](guia/2-analise.md)
3. [Entender o resultado](guia/3-resultado.md)
4. [Os quatro mapas](guia/4-mapas.md)
5. [Relatório em PDF](guia/5-relatorio.md)
6. [Configurações, idiomas e escala](guia/6-configuracoes.md)
7. [Problemas e soluções](guia/7-problemas.md)
8. [Esquema ao lado da placa](guia/8-esquema.md)

Manual em PDF: [português](Analisador%20de%20PCB%20-%20Manual.pdf) · [inglês](PCB%20Analyzer%20-%20Manual%20%28English%29.pdf) · [alemão](PCB%20Analyzer%20-%20Handbuch%20%28Deutsch%29.pdf)

## Conferir as contas

- [Verificações e critérios](verificacoes.md): o que cada regra mede, o limite e de onde ele vem
- [Consumo por rede](consumo.md): como o programa chega à corrente de cada alimentação
- [Métodos dos mapas](metodos.md): equações, constantes e hipóteses
- [Limitações](limitacoes.md): o que o resultado não garante

## A inteligência artificial

- [O Claude no programa](claude.md): as perguntas, os dados enviados, as travas e quem decide o quê

## Mexer no código

- [Arquitetura](arquitetura.md): módulos, dados e a sequência da análise
- [Desenvolvimento](desenvolvimento.md): preparar, testar, gerar o instalador, acrescentar regra ou formato
- [Leitores de arquivo](formatos.md): KiCad, Altium, Eagle, ODB++ e IPC-2581
- [Cálculo em Rust](nucleo-rust.md): funções, interface e tempos
- [3D e vídeo](3d-e-video.md): modelos, desenho e o defeito do Windows
- [Traduções](traducoes.md): textos, números e idioma novo

## Exemplos

- [Placas públicas testadas](placas-publicas.md): galeria, números e defeitos encontrados
- [Exemplo de relatório técnico (PDF)](Exemplo%20de%20relatorio%20tecnico.pdf)
