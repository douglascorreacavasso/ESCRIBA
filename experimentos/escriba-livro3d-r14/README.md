# ESCRIBA Livro 3D R14 — auditoria geométrica estática de abas

Candidato experimental aditivo sobre R13 (`d74f14e8f69a7aae2fa639f602c75611b2f530e9`). R13 já permite até 40 abas por face, quatro direções de dobradiça, subabas, faces frente/verso e ângulos independentes. O alerta anterior verificava apenas sobreposição dos retângulos irmãos em repouso. R14 acrescenta uma análise **ideal da pose atual/final por face ativa**, sem alterar ângulos, imagens, revisões, backup, OCR/HTR ou proveniência.

O motor `flap-geometry.js` calcula quadriláteros de espessura zero em hierarquia, usando os pivôs e sinais rotateX/Y, deslocamento local translateZ(2px), borda ideal de 1px e medidas da página ativa obtidas no DOM pelo código de integração. A orientação do plano e a direção da abertura permanecem independentes de outras abas. Interseção de planos não-paralelos é classificada por intervalo de corte e interior dos dois painéis; planos coplanares por área de interseção; contato de borda é separado de cruzamento interior. Hierarquia fora de ordem/cíclica, tamanho/ângulo inválido, excesso de abas ou panel degenerado produzem abstenção. A página e as abas são ideais, sem espessura, tolerâncias de construção, atrito, gravidade, dobra de material ou dinâmica.

Em Montagem/Abas, a linha de geometria mostra a contagem de alertas de cruzamento/sobreposição coplanar e contatos da pose ideal da face selecionada; o alerta anterior de repouso continua visível. O cálculo é local e somente leitura. A página em frente e a página oposta não são avaliadas entre si, nem são verificadas trajetórias intermediárias da animação. Livro fechado não recebe atualização de pose. Não é certificação física, nem prova por browser da correspondência pixel a pixel com o CSS. Nenhuma imagem/dado de desenho é reprocessado; faces originais e o diário R13 de revisão continuam intactos.

## Evidência

- 34/34 verificações analíticas novas (0,008107s em execução única): quatro dobradiças a 90° com coordenadas esperadas independentes, ortogonalidade, normal invertida a 180°, subaba aninhada com vértices esperados, ângulo irmão independente, frente/verso, cruzamento interior, contato, afastamento, sobreposição coplanar de 400px², segmento independente de 6px, camada paralela e recusas. Metadados de origem/face sintéticos inalterados. Não houve leitura de livro ou imagem pessoal.
- 7/7 verificações HTTP reais da nova rota estática no Handler loopback R13: status 200 com SHA certo, MIME JS, CSP original idêntica, Host errado 403, arquivo não listado 404, HTML com script aditivo e servidor encerrou. Nenhuma chamada OCR, GUI, browser, mídia, rede externa ou teste de instalação.
- 41 gates funcionais no escopo descrito; provas `proof-r14-geometry.json`, `proof-r14-route.json`. Não são 41 testes físicos nem validação visual.

## Reproduzir em cópia nova

Monte uma cópia candidata R13 a partir das instruções da sua rodada, mantendo CSS, HTR, review e layout originais. Sobreponha apenas os quatro arquivos desta rodada: `livro3d.js`, `livro3d.html`, `livro3d_local.py`, `flap-geometry.js`. Para a prova de CSP/diff, preserve a cópia **original** R13 de `livro3d_local.py` no nome `original-livro3d_local.py` (blob original 3424 bytes, verificar no commit R13) antes da sobreposição. Execute `node test-flap-geometry.cjs` e `python -B test-r14-route.py` na pasta de QA nova. O servidor local continua `livro3d_local.py`, sem acesso remoto. Testes não sobrescrevem prova anterior da geometria.

R13 recortes/reabertura não foram repetidos. Sem homologação de manuscritos reais, fidelidade editorial/digitalização pessoal, render de browser/3D físico, colisões entre páginas ou instalação. Candidato source-only, não promovido para produção.
