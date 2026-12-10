# M7.2 — Qualidade visual e corpus documental
Consolida M7.1 (orientação sugerida/manual, correção angular, perspectiva por cantos, sem corte automático, máscara de reflexos) e acrescenta:
- Reconhecimento de cópias exatas por SHA-256, inclusive fontes complementares.
- Sugestões de mesma página por correspondência SIFT e homografia, com confirmação explícita para anexar; sem união automática por semelhança.
- Reaproveitamento dos descritores da foto candidata durante a busca.
- Fusão fotográfica utiliza a máscara localizada de reflexos do M7.1 em vez de brilho fixo.
- Botão Corpus e duplicatas na aba Hipóteses e grafo. Resumo de frequências e vizinhanças por página cadastrada, sem pares entre páginas.
- Auditoria opcional de duplicatas antigas, não destrutiva. Não altera grupos ou exclui automaticamente páginas antigas.

## Validação
13 scripts retornaram código 0 (10 de regressão, 2 baterias anteriores de 10.000 ataques programáticos cada e 1 teste de corpus). Após alteração do motor fotográfico, repetidos os testes de corpus, fotografias, quadros e semântica, todos com sucesso. As baterias usam sementes fixas e medem invariantes específicos.
Teste sintético de corpus: foto rotacionada anexada à página existente; frequências permaneceram idênticas; foto distinta permaneceu separada.
Comparações reais selecionadas: 6 pares da mesma página aceitos, 2 pares de páginas diferentes rejeitados. São 4 pares da página de alquimia, 1 par da página 12 e 1 duplicata das partituras; não constituem uma avaliação exaustiva. A tentativa de comparar todos os 120 pares de 16 fotos excedeu o tempo disponível.
## Limites
Não é uma medição de acurácia de OCR ou tradução. Nenhum símbolo real decifrado com segurança. Busca em livros grandes e auditoria quadrática ainda precisam ser otimizadas. Não há migração automática de duplicatas antigas. A fusão não substitui automaticamente os recortes aprendidos. A orientação 180° é ambígua, confirme manualmente; perspectiva por cantos está disponível no motor, não em editor de cantos dedicado. GUI M7.2 não testada visualmente; capturas públicas são M7. Argos, teto rígido de RAM, GEP e instaladores nos três sistemas ainda pendentes. Nenhuma foto particular incluída.
