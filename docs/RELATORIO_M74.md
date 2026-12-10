# M7.4 — Alfabeto global conservador

## Alterações
- `alfabeto_global.py`: normalização de recortes para vetor 16×16, comparação de componentes conectados, lacunas e proporção; margem entre grupos concorrentes.
- Perfis inválidos ficam sem grupo. Grupos vazios não recebem novos membros automaticamente.
- Grupos existentes, leituras manuais e identificadores preservados; não há migração destrutiva.
- Auditoria somente leitura disponível em Hipóteses e grafo → Auditar alfabeto global.
- Limiares experimentais fixos (distância quadrática média 0,018, margem 0,003, diferença de log-proporção 0,28). Não são probabilidades calibradas.

## Testes
15/15 scripts passaram. 40.000 casos controlados no conjunto de regressão (10.000 novos e 30.000 anteriores). Os novos testes exercitam o índice com vetores sintéticos: 2.500 casos de cada categoria (identidade, topologia divergente, proporção divergente, empate ambíguo). Também verificam um livro sintético com duas páginas, persistência, correção manual e idempotência. Não representam agentes de IA independentes nem 40.000 traduções.

## Auditoria privada de duas páginas reais
3.224 recortes candidatos, 3.050 grupos, 106 associações a grupos existentes, 68 recortes sem perfil, 9 grupos presentes nas duas páginas, zero sequências recorrentes aceitas. Sem membros duplicados ou obsoletos. Agrupamento e auditoria/crossing: aproximadamente 3,72 s no ambiente de teste.
A fragmentação é muito elevada; a precisão visual não foi medida por falta de rótulos. Os resultados não provam que os nove grupos compartilhados correspondam a letras reais. Próxima ação: revisão de pares, validação de variantes, limiares calibrados com gabarito. Nenhuma tradução confirmada.

## Limitações
Não houve reprocessamento de todas as páginas nem validação visual da interface nesta rodada; capturas anteriores continuam no pacote. Não há limite rígido de RAM nem validação de tradução Argos/GEP. Sem imagens particulares ou banco privado na distribuição.
