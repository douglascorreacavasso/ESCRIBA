# ESCRIBA 2.4 — Plano do laboratório linguístico autônomo

Objetivo: executar a investigação localmente, sem depender de comandos repetidos no ChatGPT. Fim da fila não equivale a tradução integral. O programa deve distinguir execução, evidência, hipótese, refutação e bloqueio.

## Diagnóstico a partir do processamento real

Commit de entrada 4bc73ce09f2ee70ebfd72b3b4699d708770e5243: 1.006 imagens, 23.065 descritores, 69.195 relações candidatas, 830 grupos de faces candidatos, 787 grupos de vista única, zero faces validadas e zero traduções confirmadas. O problema não é falta de comparações visuais, mas falta de corpus canônico, segmentação linguística, referências e âncoras semânticas localizadas.

## Fases e cobertura

| Fase | Estado no código 2.4 |
|---|---|
| Pré-análise e reconciliação de vistas | Existente |
| Aprofundamento seletivo de regiões de texto | Existente (2.3.1) |
| Corpus provisório com caixas, grupos, lacunas, direção desconhecida | Integrado |
| Frequência, entropia, motivos de 2–4 unidades e extremos observados | Integrado, exploratório |
| Dependência de sequência e 99 permutações dentro de segmentos | Integrado, exploratório |
| Contrastes entre temas históricos de páginas rotuladas | Integrado, sem transferência de significado |
| Perfis de referências locais com metadados | Integrado, quando disponíveis |
| Substituição monoalfabética com faces reservadas | Motor existente acionado quando há corpus revisado elegível e referências |
| Planejador local opcional, seleção entre seis tarefas | Adaptador integrado, modelo/runtime ainda não empacotados |
| Identidade de faces e direção confirmadas | Pendente de evidência/revisão |
| Segmentação concorrente por espaço e gramática distribucional | Integradas em 2.4.1, reutilizando o motor existente; três limiares, duas orientações e avaliação de afixos em bases novas por grupos reservados |
| Morfologia gráfica aprofundada, cifra polialfabética, silabário, logografia e sistemas mistos | Motores parciais existentes; integrar e validar cada hipótese |
| Biblioteca multilíngue redistribuível, benchmark com corpus conhecido | Pendente |
| Âncoras semânticas localizadas e fonética com áudio alinhado | Pendente de evidência |
| Léxico validado e tradução independente | Pendente |
| GPU para visão, aceleração Rust e modelos locais treinados no manuscrito | Não implementados nesta versão |

O ciclo atual executa seis tarefas com checkpoints SQLite por hash de conteúdo, sem repetir etapas quando não há novos dados. A validação é bloqueada se faltam transcrição revisada e corpora de referência. Os resultados de cada etapa e pendências são registrados em RELATORIO_LINGUISTICO.json; CORPUS_PROVISORIO.json conserva caixas e lacunas. Nenhuma confirmação de idioma ou de palavra é criada automaticamente. A próxima rodada precisa de novos dados, novo algoritmo ou hipótese testável, não de repetição indefinida.

## IA local proposta

Qwen3-0.6B em GGUF quantizado (Q4, aproximadamente 0,5 GB de pesos) é candidato inicial, licença Apache-2.0. O runtime llama.cpp suporta CPU e backends CUDA/Vulkan; Rust não é requisito de execução. Ver fontes: https://huggingface.co/ggml-org/Qwen3-0.6B-GGUF e https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md. A seleção precisa ser confirmada em benchmark do projeto; não é alegação de que o modelo reconhece esta escrita.

O adaptador usa apenas arquivos locais: %LOCALAPPDATA%/ESCRIBA/IA_LOCAL/modelo.gguf e IA_LOCAL/runtime/llama-cli.exe (com DLLs compatíveis do runtime). Opcional config.json: {"gpu_layers":0}. Valor maior solicita camadas na GPU se o runtime suportar, e há fallback CPU. Sem chave, conta, HTTP ou download durante a análise. O modelo recebe métricas agregadas e escolhe somente um identificador de tarefa permitido. Não executa comandos gerados, não escreve traduções nem modifica código. Limite de 90 s por tentativa e 32 tokens; se falhar, o planejador determinístico continua. O runtime e os pesos ainda não estão distribuídos nem a inferência real homologada. Para um pacote opcional posterior, incluir versões fixadas, SHA-256, licenças, detecção de hardware e testes de CPU/GPU. O motor estatístico funciona sem IA.

## Referências locais

Na raiz do acervo, pasta REFERENCIAS_LINGUISTICAS com texto UTF-8 (até 2 MB por arquivo) e metadado JSON: {"idioma":"...","escrita":"...","fonte":"...","licenca":"...","arquivo":"corpus.txt"}. Use somente material autorizado. Até oito referências são testadas por rodada, explicitamente. TRANSCRICAO_REVISADA.json segue o formato de validacao_transcricao.py, com glifos, faces e ordem revisados. Não transformar grupos candidatos em faces revisadas automaticamente.

## Operação

Atualizar via INSTALAR_WINDOWS.bat quando 2.4 estiver homologada. Abrir CONTINUAR ANÁLISE → Continuar pesquisa linguística, usando exatamente a base que contém os checkpoints anteriores. O ciclo reaproveita as fases de texto e executa a nova fila linguística. A execução completa também inclui a fase 5. Resultados exportáveis, pausa, retomada e aviso final permanecem ativos. O coletor BAT existente recupera JSON e bancos. Não é necessário reenviar o corpus de imagens.

## Próximas baterias

1. Medir cobertura, lacunas, estabilidade da segmentação e quantidade de grupos por face, com controles positivos e negativos.
2. Comparar alternativas de direção, agrupamento de grafemas, sílabas, morfemas e delimitadores; rejeitar hipóteses que não generalizem.
3. Preparar referências multilíngues licenciadas e corpus de controle sintético/conhecido; benchmark de acurácia, tempo e memória.
4. Contrastar pistas localizadas em páginas independentes, não apenas temas gerais.
5. Testar hipóteses fonéticas só com evidência alinhada; manter fonemas desconhecidos quando não há áudio associado.
6. Validar em faces reservadas, congelando parâmetros antes da avaliação. Construir léxico com proveniência, revisão e refutação.
7. Adicionar IA local opcional empacotada e comparar desempenho com o planejador determinístico. Uma IA pequena deve escolher estratégias, não inventar uma tradução.

## 2.4.1 — distribuição unificada e gramática autônoma

O motor gramatical existente agora recebe diretamente as unidades do corpus provisório. Três limiares de distância espacial (0,35; 0,65; 1,0) e duas orientações são examinados, sem unir lacunas. As hipóteses de afixos são extraídas do treino e avaliadas em bases novas nos grupos reservados. Não há escolha de direção pelo resultado reservado nem garantia de independência física. O relatório passa a mostrar cobertura, lacunas, grupos com linhas e os cenários avaliados. Checkpoints das quatro tarefas anteriores são preservados quando o conteúdo não muda; a quinta tarefa é executada uma vez por chave. Falha no aprofundamento bloqueia o consumo de resultados linguísticos antigos. O planejador local permanece opcional; pesos e runtime não foram empacotados nesta versão.

A raiz possui apenas INSTALAR_WINDOWS.bat, INICIAR_ESCRIBA.bat e COLETAR_RESULTADOS_LOCAIS.bat. A compilação separada do investigador foi aposentada; o módulo e CLI continuam disponíveis. Nenhum acervo ou banco de pesquisa foi removido.

## 2.4.2 — segmentação por motivos aprendidos

A rede de segmentação concorrente existente é reutilizada como sexta tarefa da fila. Aprende motivos de 2 a 4 unidades exclusivamente nos grupos candidatos de treino (suporte de pelo menos dois grupos), congela custos e avalia até três caminhos por linha em grupos reservados. Exclui linhas exatamente duplicadas entre treino e reserva e preserva lacunas. Relata cobertura contra 19 permutações, amostragem determinística de até 256 linhas reservadas e até 3.000 motivos. Não comprova independência entre faces físicas nem identificação de palavras; os controles são exploratórios. A retomada limpa somente erros das fases reexecutadas e não conserva estados de pausa obsoletos. Os cinco checkpoints anteriores permanecem reutilizáveis quando o corpus e referências não mudam. Não há novo BAT ou novo motor paralelo. Pesos e runtime da IA ainda opcionais, não distribuídos.

## 2.4.3 — biblioteca textual local

Cinco amostras de obras históricas (português, inglês, alemão, francês e chinês clássico) foram incorporadas em PROGRAMA/escriba/referencias_base.json, com fonte Project Gutenberg, arquivo GITenberg, SHA do blob original, seleção e informação de direitos. Total de 40.069 letras/marcas contabilizadas na extração, antes da normalização Unicode. As amostras não são um corpus balanceado. A comparação de unigramas usa até oito janelas determinísticas de 512 unidades (ou menos quando o corpus é curto) por referência e alvo. Reporta mediana, mínimo e máximo das distâncias e inventário/entropia, sem decidir idioma ou escrita. A classificação tipológica continua em aberto. A comparação provisória antiga passa a usar o mesmo resultado, sem executar outro motor redundante. A validação tem chave própria para a biblioteca incorporada; os demais checkpoints 2.4.2 permanecem reaproveitáveis. Referências locais continuam aceitas, com deduplicação por hash. A nova biblioteca é incluída no instalador pela pipeline; não há novos BATs. Pesos e runtime de IA continuam pendentes.

## 2.4.4 — raízes distribucionais candidatas

O motor gramatical existente avalia subsequências de 2–6 unidades, em segmentos completos de 3–64 unidades, no cenário espacial fixo 0,65. Cada candidato exige pelo menos três formas distintas de treino, três contextos e dois grupos de treino. A reserva exclui formas idênticas ao treino e registra somente contextos inéditos, com linha, posição e identificadores das unidades. São testados até 200 candidatos escolhidos pelo treino. A contagem não confirma raiz, significado ou morfema; as faces ainda são candidatas. A etapa gramatical tem chave própria de versão, conservando os demais checkpoints. O painel apresenta quantas raízes candidatas aparecem em novas formas. A fila continua com seis tarefas, sem BAT novo e sem duplicar o motor gramatical. A IA local e a GPU ainda não foram incorporadas.

## 2.4.5 — semântica localizada e léxico de evidências

A tarefa existente contextos agora indexa pares contíguos sem atravessar lacunas e prepara até 200 regiões candidatas para revisão, priorizando motivos presentes em páginas com tema fornecido e em outros grupos candidatos. Rótulos ambíguos entre temas não são usados. A ausência de pista localizada é registrada como bloqueio semântico, não como conclusão da tradução. O léxico existente recebe opcionalmente ANCORAS_SEMANTICAS.json na raiz do acervo, uma lista de objetos com sha256 da imagem, caixas normalizadas exatas [x,y,X,Y] de 1 a 8 unidades contíguas, conceito, fonte e revisado_usuario=true. As caixas e a captura são localizáveis em CORPUS_PROVISORIO.json e na fila de revisão de RELATORIO_LINGUISTICO.json (campo etapas.contextos). A revisão humana da associação continua necessária; nenhuma âncora é inventada. Âncoras duplicadas são deduplicadas; associações alternativas são mantidas como concorrentes. O programa busca a mesma sequência em outros grupos e registra até 30 ocorrências por sequência, com contagem total, SHA e caixas. Sem transferência de significado, sem promoção automática ao dicionário revisado. O contexto tem chave própria que inclui a entrada de âncoras, preservando os demais checkpoints. O painel mostra pistas aceitas e regiões para revisão, e o coletor existente inclui as âncoras e transcrição revisada quando presentes. Revisar antes de publicar. Não existe ainda editor gráfico específico de âncoras. Fila com seis tarefas, sem BAT novo. IA empacotada e GPU continuam pendentes.

## 2.4.6 — IA local no pacote Windows

A distribuição oficial passa a exigir Qwen2.5-0.5B-Instruct Q4_K_M (491.400.032 bytes, Apache-2.0), revisão 9217f5db79a29953eb74d5343926648285ec7e67, e llama.cpp b13043 (MIT), com runtimes CPU e Vulkan. O empacotador baixa apenas durante a compilação, valida tamanho e SHA-256, inclui as licenças e proveniência e incorpora os arquivos ao manifesto incremental. Não há download durante o uso, conta ou chave. Os pesos ficam na release, não na árvore Git. O modelo recebe métricas agregadas, escolhe somente uma ação permitida e não executa código ou confirma traduções. A preferência é pelo modelo personalizado completo em %LOCALAPPDATA%/ESCRIBA/IA_LOCAL, seguido pelo pacote instalado. Em config.json, modo auto (padrão), cpu, gpu ou desativado; gpu_layers é opcional. Vulkan depende de driver compatível; falhas levam à CPU e, se necessário, ao planejador determinístico. O painel registra decisões reais, backend e relatório de tempo; camadas solicitadas não provam uso da GPU. O workflow exige teste de inferência CPU real pelo executável instalado e ao menos uma decisão real na fila linguística sintética antes de publicar. Testes simulados verificam fallback e rejeição de ações inválidas. A homologação física da GPU e a eficácia linguística no manuscrito permanecem pendentes. O instalador ficará maior, mas mantém atualização local por hash e preservação dos dados. Não há BAT adicional. As notas anteriores de IA não distribuída são históricas.

## 2.4.7 — interação com as evidências e retomada

No manuscrito investigado, escolha a fotografia de referência e a camada caixas. Clique em uma unidade agrupada (caixa verde). A seleção destaca o símbolo e as relações gráficas no mesmo quadro; Ocorrências abre a lista de referências de outras aparições do mesmo grupo candidato, e Registrar pista permite marcar de 1 a 8 unidades contíguas e informar conceito e origem da evidência. A confirmação explícita da associação localizada grava no ANCORAS_SEMANTICAS.json já utilizado pelo motor de contexto; a foto tem SHA-256 verificado e nenhuma lacuna pode ser atravessada. Não há promoção a tradução. As próximas execuções reaproveitam as cinco outras tarefas caso as entradas não mudem. O leitor permanece bidimensional, sem reordenar as faces fisicamente.

A auditoria de CORPUS_PROVISORIO.json da pesquisa recebida encontrou 2.255 componentes agrupados, 2.734 sem grupo e 1.410 quebras espaciais artificiais; 4.144 lacunas no indicador antigo somavam as duas últimas categorias. A cobertura gráfica de 45,20% não é precisão ou tradução. A correlação final de TEXTOS_PRIORITARIOS.json passa a ser recuperada pelo hash das entradas; a primeira execução da versão pode recalcular a correlação, as posteriores reutilizam-na se as entradas e versões coincidirem. Testes novos verificam seleção, integridade, deduplicação, bloqueio de lacunas, exportação e invalidação de cache. A 2.4.6 foi homologada em Windows e publicada com IA offline; a nova bateria da 2.4.7 ainda não foi concluída. Não há novos BATs.

## 2.4.8 — variantes caligráficas, sem contaminar o corpus

Investiga descritores de regiões sem grupo no aprofundamento textual, não necessariamente todos os 2.734 componentes sem grupo nas linhas reconstruídas. Descritores 12×12 são comparados com os membros dos grupos existentes, utilizando sete transformações fixas: original, rotação ±7°, cisalhamento horizontal ±0,12 e duas misturas de 20% com dilatação/erosão. A proposta exige custo normalizado máximo 0,24 em dois suportes de grupos candidatos de faces distintos, ambos diferentes da origem, sob a mesma transformação, com margem mínima 0,05 em relação ao segundo grupo com dois suportes quando existe. Esses limiares são exploratórios, não calibrados; não provam equivalência de grafema. Não há propagação, incorporação ao corpus ou alteração de identificadores. Registra origem, caixa, transformação, custo, suportes e ambiguidade em TEXTOS_PRIORITARIOS.json; RELATORIO.json contém apenas resumo. Caixas roxas no leitor representam propostas, não grupos confirmados. O SQLite texto_prioritario.sqlite3 guarda cada resultado em lotes de 64 e na pausa. Reutiliza a extração e a correlação anteriores; novas entradas invalidam o cache. Os testes sintéticos foram acrescentados, e a homologação Windows foi acionada usando a versão 2.4.6 como base confirmada. Nenhuma medição de ganho no livro real ainda. Próximos pontos: componentes sem descritor, segmentação de traços, avaliação de hipóteses alternativas sem modificar o corpus original e livro 3D.

## Pesquisa técnica aprofundada — 12/12/2026 (propostas, não implementação)

A release Windows 2.4.9 foi publicada e homologada; os indicadores do manuscrito continuam históricos até receber nova execução real. A prioridade é reconstruir evidência, não aumentar artificialmente a quantidade de ciclos. A pesquisa externa abaixo não representa testes de terceiros executados pelo ESCRIBA.

### Experimentos prioritários e referências primárias

| ID | Experimento e comparador | Critério de avaliação |
|---|---|---|
| E01 | Revisão de pares de vistas: SIFT/ORB existente versus LightGlue + extrator com licença compatível | precisão/recall de pares revisados, falsos agrupamentos, cobertura geométrica, tempo; não impor 200 grupos |
| E02 | Correção de perspectiva/curvatura: original, homografia e UVDoc | erro de alinhamento de pontos revisados, preservação de traços e reversibilidade; sem completar tinta inexistente |
| E03 | Binarização: Otsu, adaptativa, Sauvola, modelo neural opcional | F1 de pixels, DRD quando houver máscaras de referência e avaliação de traços perdidos; desacordo não é evidência de tinta |
| E04 | Junção de fragmentos: proximidade, eixo de linha, distância de extremos do esqueleto, tangentes, espessura | precisão de propostas em positivos/negativos revisados; manter separado, unido e divisão alternativa; nenhuma alteração canônica automática |
| E05 | Segmentação de linha curva e ordem de leitura: Kraken, polígonos e baseline | IoU de região, erros de linha/ordem; não impor leitura horizontal |
| E06 | Descritores 12×12 existentes versus HOG/esqueleto e DINOv2-S/14 congelado | recuperação top-k, precisão de pares, recall e tempo; não depender só de similaridade neural |
| E07 | Agrupamento atual versus HDBSCAN e classificação few-shot | pairwise F1, ARI e taxa de rejeição; separar variantes de classe e manter ruído |
| E08 | Transcrição por linha com classes simbólicas neutras e modelo CTC sem modelo de linguagem conhecido | SER em partição reservada, incluindo inserção/remoção/substituição; treino só com revisão de sinais, não significados |
| E09 | Hipóteses concorrentes de direção e segmentação de unidades | log-loss por unidade reservada, estabilidade por face, comparação com controles Markov, permutação por bloco, cópia e notações estruturadas |
| E10 | Decifração por substituição simples/homofônica e alinhamento fonológico condicionado a referência elegível | recuperação de chaves conhecidas, erro de símbolo, desempenho em faces reservadas; abstenção sem referência/âncora suficiente |
| E11 | Anotações de glifos e evidências: TEI g/charDecl, PAGE XML para linhas e polígonos | exportação/importação sem perder coordenadas, origem e revisão; IDs estáveis sem atribuição Unicode oficial |
| E12 | Planejador experimental com catálogo fechado de tarefas e refutação | novos experimentos únicos, ganho frente ao planejador determinístico, orçamento, retomada, controles negativos e taxa de hipóteses rejeitadas |
| E13 | Backup consistente durante execução com SQLite Online Backup API | integridade, retomada em cópia, ausência de perda de WAL; preservar coleta manual existente |
| E14 | Aceleração local de visão: ONNX CPU, CUDA se compatível, WinML/DirectML conforme ambiente | saída equivalente dentro de tolerância, VRAM/RAM pico, tempo, fallback; GPU física ainda não comprovada |
| E15 | Notação gráfica/diagramas como grafos de elementos e relações (MUSCIMA++ como inspiração) | precisão de nós e arestas revisados; não pressupor partitura ocidental ou equivalência química |

### Fontes e limites

- TRANSCRIPT (DECRYPT), algoritmo de segmentação, agrupamento e transcrição de símbolos: https://ecp.ep.liu.se/index.php/histocrypt/article/view/409 e https://github.com/decrypt-project/transcripttool. Estudar código e licença antes de integrar.
- Lost in Transcription of Graphic Signs in Ciphers (2022): https://ecp.ep.liu.se/index.php/histocrypt/article/view/403. Compara agrupamento não supervisionado e few-shot em sinais históricos.
- HR-Ciphers ICDAR 2024: https://rrc.cvc.uab.es/?ch=27&com=tasks. Benchmark de cerca de 600 páginas, distintos alfabetos e disponibilidade de treino; CER/SER mede transcrição e não tradução.
- HHCS: https://ieeexplore.ieee.org/document/11352721/. Candidato a benchmark de detecção/classificação de símbolos; licença e acesso à base a verificar.
- LightGlue: https://github.com/cvg/LightGlue. Código e pesos do matcher Apache-2.0; extratores têm termos próprios (SuperPoint restritivo). Não empacotar pesos incompatíveis.
- UVDoc: https://arxiv.org/abs/2302.02887. Correção geométrica neural por malha; avaliar licença separadamente e testar transformação inversa no acervo.
- Kraken: https://kraken.re/main/user_guide/training_recognition.html e https://kraken.re/7.2/user_guide/training_segmentation.html. Treino por linhas anotadas; não usar modelos de idiomas conhecidos como decifradores de glifos inéditos.
- DINOv2: https://github.com/facebookresearch/dinov2. Código/pesos Apache-2.0 segundo o projeto; teste congelado antes de fine-tuning. HDBSCAN: https://scikit-learn.org/stable/modules/generated/sklearn.cluster.HDBSCAN.html.
- Roman e Meyer (2024), redes siamesas para semelhança entre glifos: https://aclanthology.org/2024.lt4hala-1.12/. Semelhança gráfica não estabelece parentesco linguístico.
- Luo et al. (2021): https://aclanthology.org/2021.tacl-1.5/. Segmentação e alinhamento de cognatos com restrições fonológicas; não dispensa vocabulário de referência. Otimização combinatória e limites de casos reais: https://pmc.ncbi.nlm.nih.gov/articles/PMC12162589/.
- Revisão linguística do Voynich: https://www.annualreviews.org/content/journals/10.1146/annurev-linguistics-011619-030613; paleografia e sensibilidade à transcrição: https://muse.jhu.edu/article/754633; controles não linguísticos de Sproat: https://www.cambridge.org/core/journals/language/article/abs/statistical-comparison-of-written-language-and-nonlinguistic-symbol-systems/9D2C4213767B8A8DEBEC765AB6517955. Entropia não prova idioma ou significado.
- DescryptTool (2026): https://www.tandfonline.com/doi/full/10.1080/01611194.2026.2693460. Inspiração para bancada de agentes com ferramentas; três casos históricos não demonstram solução universal.
- Caligrafia chinesa cursiva: https://github.com/nccuviplab/CursiveChineseCalligraphyDataset; verificar termos das imagens. CASIA https://www.nlpr.ia.ac.cn/databases/handwriting/Application_form.html tem condições acadêmicas restritivas; não redistribuir sem permissão.
- MUSCIMA++ https://ufal.mff.cuni.cz/muscima modela primitivas e relações em grafos. Audiveris https://audiveris.github.io/audiveris/_pages/handbook/ é focado em notação ocidental impressa e AGPL; não é reconhecedor de notação inédita manuscrita.
- TEI: https://www.tei-c.org/release/doc/tei-p5-doc/en/html/ref-g.html. SQLite: https://sqlite.org/backup.html. ONNX Runtime: https://onnxruntime.ai/docs/execution-providers/DirectML-ExecutionProvider.html (DirectML em manutenção, WinML caminho de evolução; compatibilidade e offline a testar).

### Protocolo de avaliação proposto

Construir amostra piloto de 100 pares de capturas (mesma face/diferentes/indeterminados), 200 regiões de símbolos revisadas (incluindo casos difíceis) e 20 linhas; quantidades são metas de anotação inicial, não resultados. Particionar por grupos de vistas e, quando possível, faces físicas revisadas, mantendo imagens próximas do mesmo vídeo juntas; reservar conjunto final sem usá-lo para escolher parâmetros. Com poucas faces, relatar intervalos de incerteza e independência não comprovada. Preservar baseline 2.4.9, sementes, versões, hashes, parâmetros, negativas e erros. Cada hipótese tem estado observação/proposta/contestada/rejeitada/revisada; associação semântica e tradução confirmada exigem critérios próprios. A fila deve evitar repetir assinatura de experimento idêntica; execução prolongada tem orçamento, parada por estagnação e opção de revisão humana. O modelo local não escreve código arbitrário nem confirma interpretação. Próxima implementação recomendada: E04 + amostra piloto E01/E06, antes de treinar modelos grandes. Não há nova tradução nem medição no manuscrito nesta rodada.

## Auditoria da execução local 2.4.9 — 12/12/2026

Fonte: commit 69941906baf0ed890b9c9e1c7af5bfcd81cca8fb, pasta RESULTADOS_INVESTIGACAO, relatórios RELATORIOS_379b644cd81b. Os JSON principais são idênticos aos da pasta TREINAMENTO/RESULTADOS_INVESTIGACAO; a cópia ACERVO_REPOSITORIO contém relatório histórico de 1.006 capturas, não a execução linguística recente. Não somar as duas pastas como experimentos independentes.

- A execução recente tem 934 capturas, 760 grupos de faces candidatos, 0 faces físicas confirmadas, 757 referências textuais e 1.358 linhas provisórias. Comparação de SHA-256 com a reconciliação histórica: faltam 72 capturas, todas de PROCESSAR/QUADROS, 12 do prefixo c157ed54fe10 e 60 do 652c7d6f368a; nenhuma captura nova. Os 72 caminhos também não existem na árvore atual em TREINAMENTO/ACERVO. A causa da ausência não foi estabelecida. Não deletar nem forçar equivalência com 200 faces. Recuperar de backup/fonte de vídeo ou instalação anterior, verificar hashes e preservar checkpoints.
- 4.706 componentes, 2.097 agrupados (44,56%), 2.609 sem grupo, 1.367 quebras artificiais; cobertura histórica 45,20% em corpus diferente, portanto não é medida de regressão de precisão. 634 tipos no corpus, 643 grupos na correlação. 307 linhas sem nenhum token agrupado, 395 com um, 216 sem lacunas; maior segmento contíguo conhecido tem apenas 5 unidades. Histograma de segmentos conhecidos: 1:1102, 2:358, 3:67, 4:12, 5:6. 1.102 de 1.545 segmentos (71,33%) são unitários.
- Variantes: 39/2403 propostas, 259 ambíguas, 2105 sem suporte. Recuperação: 51/1001 descritores candidatos (500 divergências de máscaras, 395 resolução insuficiente, 54 ocupação, 1 contraste). Segmentação: 49/6045 regiões com 67 cortes candidatos; 3269 resolução insuficiente, 1499 máscaras divergentes. Cruzamento por captura e caixa exata com as lacunas reais do corpus: 32 propostas de variante, 19 descritores recuperados, 46 regiões com cortes. Não são confirmações nem contagens aditivas.
- Três motivos gráficos de duas unidades, cada um observado duas vezes. Nenhum generalizou nos 375 tokens reservados da segmentação (cobertura 0, controle 0). Estrutura: 552 pares, p exploratório 0,34 em 99 permutações; sem evidência robusta de dependência pelo teste atual. Raízes: zero candidatos elegíveis. Entropia e inventário não identificam idioma. O perfil ordenado do chinês clássico tem distância mediana 0,3828125, menor que os perfis latinos testados; isso não é correspondência visual, identificação linguística ou prova de parentesco.
- Contexto: rótulos observados de faces 7,9,10,15,16,17,18,20,21,23,24,25; somente 7,10,17,18 têm linhas no corpus (6 linhas). A interseção com as chaves de temas da tarefa contextos é vazia. Não há ANCORAS_SEMANTICAS.json, TRANSCRICAO_REVISADA.json nem REVISOES_FACES.json na árvore consultada. O código bloqueia substituição sem transcrição revisada e não houve nenhuma tradução confirmada. Seis etapas retomadas, planejador vazio nesta rodada: isso é cache, não seis novas experiências nem prova de falha da IA. Não foi executada nova decifração pelo modelo local nesta sessão.

### Plano de correção orientado a produzir resultados úteis

1. Inventário por SHA antes da análise, manifesto da sessão com versão, base, hashes, delta e aviso de fontes faltantes; oferecer recuperação seletiva e exportar a sessão certa, sem duplicar acervo ou limpar arquivos automaticamente.
2. Cadastro/revisão visual de páginas temáticas e rótulos de faces, sem exigir revisar todas as 200. Criar registro de pistas fornecidas separado das âncoras localizadas e da tradução; testar primeiro a página dos sete símbolos, a alquimia e os diagramas, somente com foto/região identificada. Não associar por ordem de arquivo.
3. Gerar fila de revisão para todos os candidatos de maior utilidade (32 variantes, 19 descritores recuperados e 46 cortes em lacunas), mostrando original e referências lado a lado. Adicionar pares de fragmentos, filtro de bordas, versões e rejeição. Recuperar detalhe de imagens originais quando existir, não ampliar pixels como se fossem informação nova.
4. Transcrição neutra parcial por linhas e cenários de segmentação, com lacunas explícitas e IDs estáveis. Separar revisão de símbolo, face e direção; permitir exploração em corpus provisório sem relaxar o portão de validação. Não criar TRANSCRICAO_REVISADA automaticamente.
5. Motor de hipóteses de leitura localizadas: construir associação candidato->conceito com evidência, alternativas, objeções, ocorrências reservadas; comparar correspondência gráfica independente e consistência contextual; gerar texto parcial com [ilegível]/[hipótese] e rastreabilidade, não preencher o restante com prosa inventada.
6. Rodar decifração exploratória em segmentos elegíveis (substituição, silabário, padrões de repetição, notações), com benchmark sintético conhecido e partições por face/grupo. Não aceitar saídas se não superarem controles e não chamar escore de probabilidade de tradução. Modelo IA propõe experimentos restritos e não promove resultados.
7. Sessão prolongada com orçamento de tempo e fila de experimentos inéditos, log de decisões reais versus recuperadas, parada por bloqueio e checkpoints. Painel deve apresentar transcrições e hipóteses localizadas, suas evidências e pendências, além dos números de ciclos. Priorizar ganhos verificáveis, não iterações repetidas.

A auditoria é de relatórios JSON e leitura de código; não reexecutou processamento de imagens, não inspecionou todos os binários e não demonstrou nova tradução. Nenhuma mudança em motores, acervo ou resultados nesta rodada.

## Leitura concorrente — primeira implementação após auditoria

Novo módulo leitura_experimental.py integrado à tarefa de validação, sem modificar seu bloqueio de corpus revisado nem a fila de seis tarefas. A etapa experimental constrói cenário separado de variantes inequívocas por SHA/caixa, mantém lacunas espaciais, não substitui tokens existentes, guarda as linhas antes/depois e fila de revisão conjunta de variantes, descritores e cortes. Reutiliza o motor de substituição com os segmentos provisórios de três ou mais unidades, nas duas direções e até cinco referências; registra recusas do motor sem enfraquecer os limites mínimos. Reutiliza também a segmentação por motivos no cenário alternativo. Nenhuma promoção automática. Cache da validação inclui propostas gráficas; demais etapas preservadas.

Teste independente sobre os JSON reais publicados (cálculo em JavaScript, não execução do novo código Python): 32 preenchimentos candidatos, unidades agrupadas 2097→2129, pares adjacentes 552→569, linhas sem lacunas 216→225. Maior segmento continua 5; pares recorrentes em grupos distintos continuam 3. Portanto ganho de continuidade pequeno, nenhuma nova palavra ou tradução demonstrada. A fila inclui as 32 variantes, 19 descritores e 46 regiões de corte coincidentes com lacunas (categorias podem sobrepor). Testes sintéticos do módulo acrescentados; homologação pendente. As 72 imagens ausentes ainda precisam de recuperação.

## Livro digital posicional — desenvolvimento 2.4.10

Fac-símile experimental por vista candidata: SVG com coordenadas da fotografia original, prévia PNG e JSON de cada caixa, incluindo identificador estável SHA/caixa, grupo quando existente, estado, máscara e métricas de concordância. O laboratório de desenho automático rastreia traços por consenso entre Otsu e limiar adaptativo; caminhos vetoriais de segmentos horizontais preservam exatamente os pixels da máscara aceita (até 384 px por recorte), sem completar curvas. Fundo azul claro e respingos determinísticos por fonte são decoração, não tinta investigada. Regiões recusadas ficam vazias e são contabilizadas; não forçar 200 páginas nem ordenar frente/verso. Livro digital na camada do leitor nativo, ZIP + índice exportados automaticamente pelo fluxo existente; SQLite por face e verificação de SHA antes de reaproveitar. Não é fonte tipográfica canônica, não possui ainda editor manual de traços e não inclui desenhos fora das faixas do corpus. Coordenadas não são retificação física do papel. Teste sintético e teste da distribuição acrescentados. Recuperadas também 72 fotos originais por objetos Git da revisão homologada, mantendo a exigência de 1.006 imagens no manifesto.

## Catálogo de ocorrências e revisão de desenho

CATALOGO_SIMBOLOS.json agrega cada região por identificador SHA/caixa e família candidata, separando as sem grupo, com link para SVG/página e exemplar gráfico escolhido por concordância dos limiares e quantidade de tinta (heurística, não validação). O ZIP também contém o catálogo. O botão Desenhar no acervo automático permite selecionar qualquer região rastreada na face, comparar o recorte original e a máscara, lápis/borracha, desfazer, restaurar e salvar com justificativa. REVISOES_DESENHO.json mantém revisões encadeadas, SHA da fonte e máscara, pixels acrescentados/removidos e estado manual candidato. Exportação inclui o histórico; a revisão manual não altera o livro automático, corpus, agrupamentos ou traduções. Ainda não há aplicação de desenhos manuais ao fac-símile nem fonte tipográfica; o editor é uma primeira ferramenta de correção controlada. Versão do cache do livro incrementada; checkpoints linguísticos preservados. Testes de catálogo, integridade e revisão adicionados. Homologação pendente.

## Busca intensiva de faces — 2.4.12

Na execução local anterior foram medidos 21.216 de 435.711 pares possíveis (934 imagens), com 675 grupos isolados. A nova opção intensiva percorre primeiro os candidatos da busca rápida e depois todos os pares restantes sem duplicação. Com 1.006 fontes únicas são 505.515 pares possíveis. O mesmo verificador geométrico e de tinta é utilizado; cobertura exaustiva não implica reconhecimento perfeito. O SQLite preserva medições anteriores, registra novos pares em lotes de até 25 e permite repetir erros. Pausa não sobrescreve relatório consolidado anterior. O inventário compara hashes com o relatório anterior e alerta sobre fontes faltantes. Prefixos de vídeo de 11 e 12 caracteres são aceitos. Não fundir faces por meta numérica; não inferir frente/verso. A execução continua pelas etapas textuais, linguísticas e livro digital após a reconciliação. Sem prazo artificial nem garantia de duração; fila finita. A execução completa em acervo real ainda não foi medida. Capturas automáticas da interface e novas estratégias de alinhamento continuam pendentes.

## Segunda passagem direcional

O verificador usa correspondência SIFT direcional; o inverso pode recuperar correspondências perdidas pelo teste inicial. Após todos os pares primários, no modo intensivo, retestar apenas negativos da lista prioritária, usando o mesmo critério geométrico e de tinta, com orientação de cobertura normalizada. Cache separado pares_inversos, contadores e links com método explícito. Não é segundo método independente de decifração nem validação física. Não altera os checkpoints primários. Teste de integração com resultados simulados acrescentado; ganhos no manuscrito ainda não medidos. A falha da homologação anterior foi no teste final da biblioteca; logs ampliados e preferência explícita de acervo corrigida, sem afirmar causa confirmada.

## Evidências da próxima execução — 2.4.13

Sessões distintas no diretório _ESCRIBA_RETROATIVO/sessoes_evidencias, diário JSONL, capturas somente da janela própria no Windows (Pillow ImageGrab com HWND, PID conferido), sem captura da área de trabalho e sem fallback. Opção marcada por padrão na interface, pode desmarcar. Início, mudança de etapa, a cada cinco minutos e encerramento, com até 120 tentativas e registro de falhas; janela minimizada ou backend indisponível não gera print fictício. EVIDENCIAS_EXECUCAO.zip e EVIDENCIAS_EXECUCAO.json representam a última sessão consolidada; sessões anteriores mantidas localmente. Exportação automática depois da consolidação, sem push, e revisão de caminhos pessoais antes de publicar. Diário permanece mesmo em desligamento abrupto, embora ZIP só seja consolidado no encerramento normal/pausa/erro. Teste sintético de integridade, limites, falhas, exportação e histórico; captura real no Windows e processamento prolongado ainda pendentes. Não é novo motor linguístico e não produz traduções.
