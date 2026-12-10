# M8.7u — Decomposição espacial de traços

O motor tracos_locais.py extrai caminhos de um grafo de pixels do esqueleto. Cada aresta é percorrida uma vez, incluindo ciclos; conexões diagonais redundantes são evitadas. Não estima a ordem de desenho. Segmentos de comprimento inferior a 8 ficam fora da comparação. Retas e pontos são contabilizados, mas não recebem equivalências. Até 24 curvas por tratamento são comparadas com 24 amostras equidistantes em comprimento, centradas e normalizadas. A orientação não é eliminada. O alinhamento guloso exclusivo limita reutilização de partes. Limiar .055 e razão mínima .45 são heurísticos. A cobertura usa o comprimento de todos os segmentos elegíveis, inclusive retas.

## Resultado privado resumido (sem imagens)
10 regiões anteriores, 45 pares, 41 com algum pareamento nos três tratamentos; todos os 30 pares com controles visuais e 11 dos 15 restantes. 4.762 caminhos extraídos somando 30 máscaras, 1.005 curvas elegíveis; 17 máscaras truncadas a 24 curvas. Não são caracteres únicos. O par 19/SN-B foi sexto em cobertura mínima entre tratamentos, 0,083483 (mediana 0,104085). Os cinco primeiros pares envolvem controles. Não há especificidade comprovada, equivalência linguística, tradução ou pronúncia. Não se deve tratar controles visuais como negativos linguísticos conhecidos. As três máscaras derivam da mesma foto.

## Validação
200 cenários novos (100 grafos com conferência de arestas, 100 curvas com translação e reversão), testes de ciclo, linhas, unicidade e integração. Regressão de isolamento e recorrência; 10 métodos unittest no total. Acionamento e salvamento da nova ferramenta sob Xvfb Linux. Não houve homologação Windows, regressão integral, calibração linguística ou integração com executor autônomo. Sem dados privados no ZIP.
