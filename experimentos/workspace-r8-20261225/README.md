# ESCRIBA R8 — fluxo claro de projetos, revisão e atlas (candidato, NÃO homologado visualmente)
  
**Base** R7 funcional 08db98130f9ee901c9afe19efd0db334f6751c16, cumulativa R6 frameless. Sem substituição de instalação em execução. O PDF final do Douglas define 16 mesas canônicas claras; referências dark são variantes históricas, não padrão. 25 imagens, quatro duplicadas, 21 layouts únicos. R8 não afirma reprodução pixel-a-pixel ou homologação de todos os prints. Os dados, números, traduções e porcentagens ilustrativos do PDF/imagens não são transpostos como resultados.

## Implementado e provado em escopo sintético
- Biblioteca inicial, Livro Azul vinculando apenas o acervo configurado, sem reimportação nem processamento automático.
- Acervo: grade responsiva 3/4 colunas, 12 por página, estado marcações disponíveis/pendente, pesquisa, miniatura de origem, contagens reais do índice de teste. Sem timeline de vídeo inventada. Abrir projeto e selecionar cartão levam à página certa.
- Revisão: zoom/fit, caixas reais de captura, sinais sem grupo, arraste para localizar ausência ou ajustar caixa existente, recortes original e ajustado da fotografia, status e feedback persistido em ledger por projeto/página/SHA, rótulo candidato sem fusão de faces. Reabertura, rejeição de origem divergente, proteção de rascunho inclusive fechar. Nenhuma alteração de pixel ou promoção de hipóteses. Aprender/reaplicar não homologados.
- Léxico/Atlas: grupos e ocorrências da indexação existente, miniaturas de recortes reais, paginação e passagem para a ocorrência exata. Sem similaridades, centroide ou confiança fictícia; fusão/reagrupamento/alfabeto permanecem funções técnicas legadas.
- Menu 16 claro e busca Ctrl+K, controles de janela integrados; 29 funções prévias não removidas. Sete ações legadas verificadas com contexto ausente; quatro silent no-op viraram explicações, três já apresentavam contexto explícito. Identificação de página no acervo é anotação separada. Imagem avulsa usa seletor existente; desenho avulso seleciona arquivo e abre editor nativo em pasta própria, candidato manual sem inventar símbolo.
- Visão: reproduzido IndexError do HoughLinesP em OpenCV 5.1.0 (0,4) vazio; adapter aceita None, (N,1,4), (N,4), rejeita formatos inválidos e normaliza empty; teste real de importação de página geométrica agora passa. Pin >=4.8,<5 para instalação futura. Nenhuma dependência instalada nem alteração compartilhada. Fallback global Pillow/skimage ainda não provado (módulos existentes importam cv2).

## Mapa 16 mesas, por estado
1 Acervo — nova vista operacional.
2 Melhoria & Extração — entrada para mesa técnica existente; split/restauro/dewarp/Sauvola e sliders dedicados pendentes.
3 Estrutura Diagramas & Blocos — entrada nativa estrutura, edição visual dedicada pendente.
4 Ensino — nova revisão/ensino com feedback/caixa/recorte; laço/pincel/polígono e treino por amostras dedicados pendentes, editor nativo avulso disponível.
5 Léxico & Grupos — nova vista atlas vinculada ao índice; ações de fusão, centroide e aprendizado permanecem pendentes na vista nova.
6 Cruzamento Símbolo×Símbolo — entrada atlas técnico existente; oito orientações/inversão e heatmap dedicado pendentes.
7 Atlas Visual & Glifos — vista atlas operacional compartilhada por grupos, subvista específica fiel pendente.
8 Composições & Raízes — entrada composições experimental existente, estrutura dedicada pendente.
9 Repetições Espaçadas & Probabilidade — recorrências técnicas de livro local; gráficos Markov/Zipf/entropia e janelas dedicados pendentes.
10 Base Línguas & Cruzamento — biblioteca técnica existente, layout e comparação dedicados pendentes.
11 Língua Cantada — morfologia/fonética técnica existente, sintetizador/IPA/cadência ainda não validados.
12 Decifração Experimental — entrada existente, MCMC dedicado e prova pendentes.
13 Tradução Probabilística & Transcrição — mesa técnica para livro local; tabela e alternativas probabilísticas dedicadas pendentes.
14 Memória / Grafo / Fila — memória/grafo legado, canvas visual+JSON e docking dedicados pendentes.
15 Fábrica de Documentos — explicitamente pendente motor/template/export; sem ATS/ABNT alegados.
16 Digestor AI-ready — explicitamente pendente chunks, entidades, Q&A e exportações; sem resultados fictícios.
  
## Testes
58 verificações GUI em páginas geométricas sintéticas: navegação, 16 entradas, contexto, arquivo escolhido, ajustes de caixa, recuperação de feedback, SHA preservado, 1366/1672 dimensões. 4 checks de densidade em 14 folios geométricos marcados QA (12 cartões, próxima página 2, 4 pendentes, atlas 10 recortes). 12 testes visão: shapes, orientação, 4 rotações e importação completa local sintética. São 74 verificações distintas, não 74 funcionalidades ou 16 bancadas homologadas. Recortes, textos e contagens de todos os screenshots são QA. Nenhuma página real lida/testada.
  
## Instalação
Não compilado R8; fontes isoladas e hashes. Instalação 2.4.24 aberta na última verificação. Aguardar encerramento seguro, manter mutex ESCRIBA.Desktop.Main, teste frozen separado em perfil sintético; backup integral e restauração, preservar corpus e dados, não misturar alterações cognitivas. Não promover main. R6 build preservado para fallback; aplicar diff R8 sobre R7/R6 publicados, não sobre alterações concorrentes.
