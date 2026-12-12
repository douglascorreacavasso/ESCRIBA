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
