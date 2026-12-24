# ESCRIBA — texto livre R5: grafo de continuidade de traços (24/12/2026)

**Avanço parcial, reprovado para promoção.** Quatro fotos de faces rotuladas distintas dos ensaios R2/R3/R4, com seis linhas e controle diagramático. A identificação das faces de alguns vídeos de R1 é incerta, não é prova universal de não sobreposição física. 50 regiões deliberadamente anotadas antes de testar: 38 claras (14 dev e 24 reserva), 12 incertas; apenas contorno/grupo gráfico, não identidade de caracteres. Fotos autorizadas preservadas por SHA. O lock de 8 configurações foi calculado apenas no desenvolvimento, selecionando limiar 0,23, margem de concordância 0,08 e custo de desconexão máximo 0,10. Reserva pontuada uma vez após lock.

## Método
Comparação real com recorte nativo ESCRIBA, remapeamento de coordenadas, R2/R3/R4 com seus locks fixos. R5 acrescenta máscara fraca/principal/forte em três limiares, trajetórias locais de energia por R4, concordância das trajetórias, penalidade pelo corte de componentes fortes e grafo de proximidade que só permite reunificação de satélites verticalmente alinhados e pequenos, evitando união de dois corpos grandes. Limita recursão, não corta quando evidência conflitante, caixas largas ficam incertas. Mercado de uso: somente ROI longa pré-selecionada; abstenção do diagrama por forma, não reconhecimento. AutoCrop standalone não localizado; recorte nativo executado; sem novos dados de aprendizagem, sem LLM e somente CPU leve.

## Reserva 24 referências positivas
| Método | Aprovados | Omissão | Fusão | Fragmentação | Inadequada | Caixas no diagrama |
|---|---:|---:|---:|---:|---:|---:|
| Nativo | 0 | 7 | 0 | 11 | 6 | 251 |
| R2 | 7 | 0 | 0 | 14 | 3 | 0 |
| R3 | 13 | 0 | 2 | 4 | 5 | 0 |
| R4 | 13 | 0 | 0 | 5 | 6 | 0 |
| R5 | 15 | 0 | 0 | 4 | 5 | 0 |

Ganho de dois acertos sobre R3 e R4 (54,2%→62,5%; +8,3 pontos percentuais), sem omissões nem fusões, uma fragmentação a menos que R4. 5/5 e 6/6 em duas linhas visualmente espaçadas; 3/5 em grupos grandes e 1/8 em linha densa, versus R4 4/5, 6/6, 0/5, 3/8 (os resultados por linha constam no JSON). A prancha visual privada confirma que R5 ajusta dois grupos que R3 unia e evita cortes indevidos em grupos grandes do R4; a escrita pequena densa continua falhando. Contornos de alguns grupos capturam ruído/linhas adjacentes. O gate reserva ≥80%, superior ao melhor controle, sem aumento de omissões ou de fusão/fragmentação e zero caixas de controle, não passou. Não aplicar à instalação, às 28 faces ou a 54.301 componentes ainda pendentes, não usar como saída de OCR. Nenhuma tradução nem treino. Não usar esta reserva para ajuste futuro.

Próximo passo recomendado: estimar a altura e inclinação da linha por faixas locais para separar ruídos adjacentes antes do grafo, e tratar texto denso separadamente da escrita grande. Contudo, faces seguramente inéditas com rótulos e qualidade de linha ficaram escassas no conjunto atual; algumas das fotos restantes têm identidade desconhecida ou são detalhes/duplicatas. Nova reserva exige curadoria de faces inéditas e captura mais nítida. Não inferir frases ou tipo de escrita a partir de caixas.

Só código parametrizado e agregados públicos. As quatro fotos, recortes, referências manuais e sete recibos individuais permanecem privados. Nenhum arquivo do programa instalado alterado.
