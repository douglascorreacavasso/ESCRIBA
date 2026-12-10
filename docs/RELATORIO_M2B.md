# M2B — Fotografias da mesma página
- Nova função Fotos da página: escolha a página principal e as fotos complementares (até 12). Os arquivos são registrados na própria página, sem criar páginas adicionais.
- Alinhamento SIFT + RANSAC, teste geométrico e fusão experimental por nitidez e penalização de reflexos. Mapa de proveniência PNG de 16 bits: 0 = original; demais números = índice da fonte.
- A fusão não substitui os recortes anteriores. Inspecione visualmente a geometria e as possíveis descontinuidades; não é reconstrução garantida de traços.
- Matriz de relações: ordenação das distâncias por receita, sem atribuir significado nem probabilidade.
- Testes reais: quatro fotos complementares aceitas; pontos concordantes 704, 139, 342, 253; erros medianos de reprojeção 0,955; 1,459; 0,845; 1,421 pixels. Tempo do ensaio ~3,56 s, sem I/O de gravação.
- Testes sintéticos: rotação, recorte, rejeição de imagem sem pontos, persistência e deduplicação. Três scripts de testes passaram. Não houve teste visual do desktop, teste extensivo com outras páginas, nem medida de RAM nesta rodada.
- Não foi implementada nova detecção automática dos oito elementos/quatro receitas, nem decifração ou tradução. A fusão precisa de revisão humana antes de uso linguístico.
- Fotos particulares e dados de teste reais não incluídos no ZIP público.
