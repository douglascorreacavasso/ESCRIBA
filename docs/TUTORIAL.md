# Primeiro livro
1. Novo livro → nome.
2. Importar fotos → uma foto principal por página; use Fotos da página para fotos complementares.
3. Páginas e recorte → selecione a etapa e ajuste o zoom.
4. Agrupar → Alfabeto e correções → revise recortes, registre pistas e mova símbolos.
5. Estrutura / Quadros → marque regiões; perfil de alquimia somente na fotografia vertical de referência.
6. Hipóteses e grafo → Biblioteca linguística: importe TXT autorizado; compare padrões.
7. Morfologia, Decifração e Composições: investigue candidatos, nunca trate pontuação como tradução.
8. OCR e tradução local: selecione idioma conhecido e modelos instalados.
9. Memória e grafo → Revisar livro após correções; registre evidências e contradições.
10. Feche o programa antes de copiar PROGRAMA/DADOS para backup privado.
\n## M7.2 — Importação de fotografias\nInforme a rotação anti-horária; cancelar a pergunta mantém a sugestão automática, que deve ser revisada. Ao surgir uma correspondência geométrica, confirme somente se for a mesma página. Em Hipóteses e grafo, Corpus e duplicatas apresenta o resumo documental; a auditoria de duplicatas antigas é opcional e não exclui nada.\n

# M7.3 — Auditoria e cruzamento documental
- Exclusão de diretórios de importação .tmp da lista de páginas, preservando IDs antigos.
- Símbolos sem grupo não entram em frequências ou pares; interrompem sequências.
- Sequências de 2 a 4 grupos dentro da mesma palavra segmentada, suporte mínimo de duas páginas cadastradas, ocorrências rastreáveis.
- Interface: Hipóteses e grafo > Corpus e duplicatas.
- 10.000 cenários aleatórios novos comparados a uma implementação de referência independente; todos passaram.
- 20.000 casos anteriores de geometria/reflexos reexecutados com sucesso.
- 14 scripts de regressão passaram (memória e morfologia inicialmente falharam após filtro excessivamente restritivo; corrigido e repetidos com sucesso).
- Não houve nova análise das fotografias reais, teste visual, tradução confirmada, validação de RAM ou de instaladores. Duplicatas antigas não confirmadas ainda podem inflar o suporte. A segmentação não garante palavras reais.

M7.4: após Agrupar, abra Hipóteses e grafo → Auditar alfabeto global. Revise grupos e recortes não classificados.

### Gramática experimental (M7.6)
Na aba Hipóteses e grafo, clique em Gramática experimental após agrupar as páginas. Compare as duas ordens e examine afixos e pistas. Nenhum resultado constitui tradução confirmada.


# M7.8 — Dicionário experimental
Novo módulo `escriba/dicionario.py` e tela em Hipóteses e grafo → Dicionário e tradução parcial.
Registra sequências de grupos, significado, fonte, peso experimental e estado em SQLite por livro. Histórico preservado; último registro de cada significado prevalece. Tradução parcial só exibe uma leitura explicitamente validada pelo usuário e sem alternativa ativa; caso contrário mostra □. A validação humana não prova tradução. Qualquer alteração de membros de um grupo invalida conservadoramente a assinatura anterior e exige revisão, inclusive a inclusão de exemplares novos. Usa limites provisórios de palavras; não resolve segmentação nem sintaxe.
Teste `teste_dicionario.py`: 10.000 sequências aleatórias de estados e controles específicos de persistência, alteração de grupo, conflito e refutação, aprovados. Não foi executada a regressão integral, nem testada visualmente a tela, nem reprocessado o livro real. Nenhum símbolo real decifrado nesta rodada.

## M8.7d
Abra Hipóteses e grafo → Séries e narrativas; selecione a série, analise e rastreie. Em Zoom isolado / revisar ocorrências, selecione uma ocorrência, abra o zoom e registre Semelhante visualmente, Diferente ou Incerto. A decisão fica no livro local e somente o par idêntico é reconhecido em nova busca.

### M8.7f
Em Hipóteses e grafo, abra Séries e narrativas, analise a série e clique Investigar partes e raízes gráficas. Em Léxico de evidências e correções selecione a investigação e inscrição, informe conceito e justificativa e registre pista/rejeição/incerteza. Nenhuma dessas decisões confirma automaticamente tradução.

M8.7h: abra Zoom isolado → Investigar forma e fonética, ou Séries e narrativas → Perfis gráficos e fonética da série. O resultado JSON é guardado localmente por livro. Compare os alertas antes de considerar qualquer hipótese.


## M8.7j
Consenso de traços em fotografias complementares; veja [notas e limitações](M87J_NOTAS.md).


M8.7o: menu Investigação → Grafo e fila de investigação. Execute antes a análise de raízes; selecione a investigação e clique Recalcular fila. Consulte M87O_NOTAS.md.


## M8.7s
No Zoom isolado, cadastre regiões; em Investigação → Recorrências entre páginas, selecione e investigue, depois salve os grafos. Veja M87S_NOTAS.md.

## M8.7t — Comparar traços centrais
Em Investigação → Recorrências entre páginas, selecione 2 a 64 regiões cadastradas no Zoom isolado e clique em Comparar traços centrais. Salve o relatório. Compare as quatro representações (base, central, traco_base, traco). A posição é relativa ao conjunto selecionado. Não use diferenças de distância entre representações como confiança de tradução. Para revisar molduras conectadas, cadastre um recorte manual mais interno, preservando o recorte original.

## M8.7u — Comparar partes
Em Investigação → Recorrências entre páginas, selecione 2 a 32 regiões cadastradas e clique em Comparar partes. Salve o relatório. A cobertura mede o comprimento elegível pareado, não a identidade do símbolo. As caixas estão no sistema de coordenadas do esqueleto apertado e redimensionado; use origem_xy, dimensao_antes e shape para retornar ao recorte.

## M8.7v — Gramática gráfica
Investigação → Recorrências entre páginas → selecione de 2 a 32 regiões → Gramática gráfica → Salvar relatório. Compare com Comparar partes e com o símbolo integral. Um resultado vazio não prova diferença linguística. As relações representam geometria, não a ordem temporal de escrita.

## M8.7w — Reconhecimento adaptativo
Investigação → Recorrências entre páginas → selecione 2 a 32 regiões → Reconhecimento adaptativo → Salvar relatório. Compare escore_pior, escore_mediano, controles_concorrentes e os resultados estritos incorporados. Conexões incertas são hipóteses de proximidade, não reconstruções. Nenhum significado é transferido.


## M8.7x — Assinaturas distintivas
Em Investigação → Recorrências entre páginas, selecione 2 a 32 regiões cadastradas de várias páginas e clique em Assinaturas distintivas. Verifique a amostra externa de cada tratamento, os controles concorrentes e os escores brutos e ponderados; salve o relatório. Raridade local não é valor fonético nem frequência do livro completo.


## Raízes e modificadores (M8.7y)
Abra Investigação → Recorrências entre páginas, selecione uma ou mais regiões e clique em Raízes e modificadores. Salve o relatório. As referências previamente cadastradas no livro são consultadas localmente; os valores de referência não são transcrições.

## Mesa V2
Consulte MESA_TRADUCAO_V2.md para o fluxo de investigação colaborativa sem conhecer a língua.

### Notação gráfica (V4)
Na Mesa, selecione uma área ou deixe sem seleção e clique em Notação gráfica. Compare os candidatos com sua marcação. A classificação gráfica não traduz a inscrição.
