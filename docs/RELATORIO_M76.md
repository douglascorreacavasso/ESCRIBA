# M7.6 — Gramática e fonética experimental

Novo módulo `escriba/gramatica.py`: palavras candidatas completas, exclusão de palavras com glifos não agrupados, recorrências em páginas distintas, candidatos a prefixos e sufixos com bases distintas, distribuição posicional, comparação da ordem registrada com a ordem inversa e inspeção de pistas fonéticas concorrentes e obsoletas. Interface: Hipóteses e grafo > Gramática experimental.

Teste executado: 10.000 documentos sintéticos aleatórios, comparando contagens com referência independente e simetria de afixos sob inversão. Aprovado. Compilação Python aprovada. Não houve teste visual, regressão integral nem processamento das fotografias reais nesta rodada. Não há tradução ou pronúncia confirmada. Os limites de palavra dependem da segmentação anterior. Não há novos modelos nem downloads.
