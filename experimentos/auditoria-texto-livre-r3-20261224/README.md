# ESCRIBA — texto livre R3, 24/12/2026

**Reprovado para promoção.** Experimento privado isolado no Windows com fotos já autorizadas, não intervenção na instalação. A segmentação de linhas por projeção de colunas era a hipótese para reduzir fragmentações/fusões de R2. Não interpretar grupos visuais como letras, palavras ou traduções.

## Método
- Antes de testar, anotação visual aproximada congelada de 31 regiões (20 claras, 11 incertas) em quatro novas linhas de quatro faces: seis referências claras no desenvolvimento, 14 na reserva, e um controle de diagrama. A anotação preliminar delimita traços/grupos, não identidade de símbolos. 12 configurações R3 comparadas apenas nas duas linhas de desenvolvimento; lock (limiar 0,23, unir lacuna de 2 px) antes de executar reserva. R2 mantido com os parâmetros do lock anterior.
- Recorte nativo ESCRIBA (`preparar` e `recortar_pagina`), coordenadas remapeadas à imagem original e comparação com referência gráfica pelo avaliador R1. AutoCrop independente não encontrado na instalação consultada; não alegar uso dele. O motor R3 propõe caixas sem interseção horizontal em uma ROI longa previamente selecionada e não processa páginas completas.
- Imagens originais conferidas por SHA antes/depois. Prancha privada vista lado a lado (original, caixas manuais, nativo, R2, R3), sem publicação de pixels, regiões, nomes das fotos, IDs ou caminhos. 

## Reserva: 14 referências claras
| Método | Acertos | Omissões | Fusão | Fragmentação | Inadequada | Caixas no diagrama |
|---|---:|---:|---:|---:|---:|---:|
| Nativo | 0 | 11 | 0 | 1 | 2 | 150 |
| R2 | 9 | 0 | 2 | 3 | 0 | 0 |
| R3 | 7 | 0 | 6 | 0 | 1 | 0 |

Linha esparsa: R3 5/5 vs R2 4/5. Linha compacta: R3 2/9 vs R2 5/9. Na inspeção visual, a projeção global uniu vários traços adjacentes em uma caixa longa; embora remova sobreposição de caixas, tende a fundir signos compactos. R3 melhorou a linha esparsa, mas não o resultado global. A rejeição do diagrama R3 decorre de geometria (ROI não longa) e não identificação semântica de desenhos.

Critério predefinido: ≥80% dos claros em reserva com IoU ≥0,5 e correspondência dominante, superar R2, sem novas omissões ou aumento de fusão+fragmentação, zero caixas em diagrama. R3 50%, versus R2 64,3%, portanto falhou. O baseline R2 de 4/10 era outra reserva, já avaliada; não foi usado para afirmar ganhos entre conjuntos distintos. Não reavaliar a mesma reserva para tuning. Não aplicar às 28 faces nem tratar 54.301 componentes nativos pendentes como signos reconhecidos. Não transferir candidato para aprendizagem nem inventar frases.

Próxima hipótese dirigida: cortes locais de mínima energia em vales de tinta considerando posição vertical, separação por traços dominantes e abstenção para conectividade ambígua. Necessita novas linhas anotadas, validação cega, pares positivos de identidade confirmados por curadoria, e luz uniforme. As imagens e os recibos individuais permanecem privados.

Este diretório contém apenas algoritmo, script executor parametrizado (requer os módulos nativos e avaliador R1 pré-existentes, e referências privadas), métricas agregadas e documentação. Não é instalador, integração, nem prova de reconhecimento.
