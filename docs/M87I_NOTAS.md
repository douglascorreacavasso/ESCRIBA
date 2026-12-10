# M8.7i — Recaptura e diagnóstico de linhas

- Zoom isolado: alternativas não destrutivas de tinta sem linhas e máscara de linhas candidatas. Longas linhas horizontais de contraste moderado são candidatas; tinta de alto contraste e cruzamentos são protegidos. Não garante separar escrita de papel.
- Perfil fonético: diagnóstico de linhas e perfil alternativo, sem substituir o consenso anterior nem contar a máscara derivada como evidência independente.
- Comparar foto melhor da mesma região: estima homografia usando SIFT e projeta caixa para a nova fotografia, mede amostragem nativa, sinaliza duplicata exata e recorte fora da nova foto. Requer revisão; não funde imagens nem altera conhecimento.
- Identificar página: rótulo manual persistente, independente do identificador interno; não mescla registros. Plano de novas fotos: lê relatório JSON com contraste_janelas, agrupa alertas por SHA e associa rótulos cadastrados quando disponíveis.
- Fotos complementares podem ser anexadas pela ferramenta Fotos da página existente. A comparação de recaptura não anexa automaticamente a fotografia.
- Testes: 1000 casos de conservação/proteção de cruzamento, teste de projeção 2x, duplicata, foto incompatível, região ausente; 1000 controles de perfil e 1000 de zoom reexecutados. 103 arquivos Python compilados. Janela principal e zoom abertos sob Xvfb Linux; não homologado no Windows.
- Não inclui fotografias ou dados privados. As medidas de contraste e amostragem não são confirmação de significado ou pronúncia. O filtro de linhas ainda precisa de validação por anotações humanas.
