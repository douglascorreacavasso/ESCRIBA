# ESCRIBA — grafo de evidências v3, candidato 31/12/2026

Correção conservadora: o corpus usa apenas a foto de referência de cada face candidata. O grafo passa a exigir SHA de 64 dígitos registrado como referência única daquela face; não aceita captura de outra face, SHA ausente ou SHA compartilhado. Linhas duplicadas e caixas inválidas não geram vínculos. Propostas com face declarada divergente não ligam evidências. Reuso do grafo derivado exige conteúdo integral igual ao recalculado, e não apenas a chave armazenada.

## QA cloud (Python 3.12; fixtures sintéticos, sem dados do usuário)
- `smoke_grafo_evidencias.py`: conflito, acervo de referência, SHA inválido, SHA não unívoco, duplicata, proposta divergente, caixa inválida e cache adulterado.
- `smoke_reconciliacao.py`: vista/detalhe, negativo, busca, pausa/retomada, ORB.
- `smoke_correlacao.py`: controles negativos e checkpoint.
- `smoke_linguistica_autonoma.py`: corpus/lacunas, textos de referência incorporados, alternativa e livro digital.
- Todos os quatro scripts passaram; compilação dos dois arquivos Python alterados e `git diff --check` sem falhas. O teste de linguística exigiu incluir o JSON de referências incorporado no checkout parcial; sem ele, a baseline e o candidato eram inconclusivos. Com os recursos existentes da versão real, passou.
- Não houve tradução confirmada, novo treino de pesos, acesso a caderno/PC, instalação física ou merge. O grafo é consultivo e reprodutível, não um dicionário semântico.
