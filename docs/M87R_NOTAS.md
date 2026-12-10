# M8.7r — Auditoria intergrafos

Menu Investigação → Cruzamento de grafos. Salve os grafos anteriores dentro do mesmo livro (Grafo e fila de investigação → Salvar grafo JSON); selecione os arquivos e clique em Cruzar selecionados. Salvar relatório grava JSON separado no livro. Não altera o alfabeto, o grafo fonte, as revisões ou o léxico. Os cruzamentos são candidatos a revisão humana e ainda não integram o executor automático.

- Elimina cópias exatas, agrupa hipóteses por recorte e conceito, conta identificadores de relatos sem pressupor independência linguística.
- Separa divergências de revisões, presença/ausência, tema e identidade de página. Uma versão antiga pode explicar a divergência; não resolve automaticamente.
- Investiga janelas exatas compartilhadas e janelas cadastradas posteriormente como inscrições; não transfere significado nem fonética.
- Limites: 64 grafos, 32 MB de arquivos por lote, 100 mil registros. Não é um limite de RAM de 2 GB. Operação síncrona; livros grandes podem bloquear temporariamente a janela.
- Testes: 1000 cenários intergrafos, 1000 grafo anterior, 1000 dependências do ciclo anterior, abertura e acionamento de selecionar/cruzar/salvar em Linux. Não houve homologação Windows nem regressão integral.
- Auditoria privada real com duas versões da mesma investigação e uma cópia: 70 nós, 190 versões de arestas, 42 hipóteses, um relato, nenhuma ponte ou divergência detectada, zero traduções. Relatório e fotografias privados não incluídos no pacote.
