# M8.7l — Alinhamento narrativo condicional

Em Hipóteses e grafo > Séries e narrativas, analise uma série e clique em
Investigar ordem e funções das inscrições. Informe opcionalmente um conceito
candidato do último acontecimento cronológico. O programa salva um relatório
local JSON sem alterar as imagens, o léxico ou o alfabeto.

O motor usa programação dinâmica para contar arranjos monotônicos, em duas
direções. Modelo lacuna: cada evento elegível aparece uma vez e inscrições
extras ficam sem evento descrito. Modelo desdobramento: cada evento elegível
aparece pelo menos uma vez, permitindo várias inscrições consecutivas por
evento. Os dois modelos pressupõem cobertura completa dos eventos extraídos.
Não abrangem todas as relações narrativas possíveis. Contagens não são
probabilidades. Nenhuma tradução é confirmada. A classificação espacial de
rótulo não decide se a escrita é fonética, ideográfica ou mista.

A pista final é comparada aos conceitos extraídos literalmente e não filtra
automaticamente arranjos. Incompatibilidade pode decorrer do relato incompleto
ou da insuficiência lexical. Não refuta a pista do usuário.

Validação: 1.000 casos novos contra enumeração independente; regressões
narrativa e de contraste (1.000 casos anteriores), teste de persistência e
compilação. Não houve homologação visual, Windows ou regressão integral.
