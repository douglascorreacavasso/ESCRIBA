# ESCRIBA — texto livre R4: corte local por energia de tinta (24/12/2026)

**Reprovado para aplicação**. Novo experimento com recortes originais autorizados, quatro faces não usadas nos ensaios R2/R3 (duas dev, duas reserva), cinco linhas e um controle de diagrama. 37 regiões anotadas antes da execução, 25 positivas geométricas claras (7 dev, 18 reserva), 12 incertas. Não se trata de identificação de caracteres. O lock comparou 16 combinações exclusivamente no dev; selecionou limiar 0,18, lacuna 2 px, razão largura 0,8, máximo 5% pixels de tinta cruzados. Nenhuma configuração ajustada na reserva.

## Hipótese
Partir de uma máscara de tinta local sem pautas horizontais extensas; para caixas largas, calcular uma trajetória de menor energia por programação dinâmica que penaliza atravessar tinta e seus vizinhos, custos de movimentação lateral, e margens mínimas. Cortes apenas quando ambas as partes mantêm tinta suficiente. Limitar profundidade e abster em ROI não longa. Caixas são aproximadas e podem se sobrepor devido à trajetória não vertical; tratar como propostas de revisão. Recorte nativo ESCRIBA preparar/recortar_pagina usado de fato, com remapeamento de coordenadas. AutoCrop standalone não localizado. Comparação com R2/R3 usa locks anteriores. Os hashes das quatro fotos foram rechecados ao término.

## Resultado em 18 regiões positivas na reserva
| Método | Recorte aprovado | Omissão | Fusão | Fragmentação | Caixa inadequada | Caixas no diagrama |
|---|---:|---:|---:|---:|---:|---:|
| Nativo | 0 | 5 | 0 | 12 | 1 | 27 |
| R2 | 1 | 0 | 0 | 16 | 1 | 0 |
| R3 | 7 | 0 | 6 | 4 | 1 | 0 |
| R4 | 7 | 0 | 0 | 8 | 3 | 0 |

R4 eliminou as seis fusões do R3 na nova reserva, e reduz o conjunto fusão+fragmentação de 10 para 8; troca parte do erro por fragmentação (4→8) e caixas inadequadas (1→3), portanto acerto permanece 38,9%. Linha esparsa de cinco grupos: 3/5 vs R3 2/5; linha de seis grupos: 4/6 vs R3 5/6; linha densa de sete grupos: ambos 0/7, com fusões convertidas em fragmentações. Inspeção visual privada confirmou: cortes locais desfazem o grande bloco da linha densa, mas alguns grupos ficam divididos incorretamente, outros têm caixa superposta. O controle diagramático é abstenção por formato, não reconhecimento de diagrama.

Gate previamente definido: 80% das referências claras numa reserva inédita, superar melhor controle R2/R3 e não piorar omissões/fusões+fragmentação, nenhuma proposta no controle. Reprovado. Não aplicar às 28 faces nem aos 54.301 componentes nativos pendentes. Nenhum treinamento, promoção, leitura semântica ou tradução. A anotação visual tem incerteza de limite; não é chave linguística nem laudo independente.

Próxima hipótese: modelar continuidade do mesmo traço com grafo local e custo de desconectar componentes, considerar várias escalas e escolher cortes por evidência concordante; preservar fronteiras ambíguas como revisão manual. Nova reserva visual precisa ter linhas suficientemente claras; não ajustar nesta reserva nem recorrer a pistas semânticas inexistentes. Não usar qualquer imagem privada em publicações. Arquivos públicos são código parametrizado e métricas agregadas; a referência, as fotos e a prancha ficam locais.
