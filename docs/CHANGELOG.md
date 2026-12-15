## Correção 2.4.24
- Homologação 49400277670 falhou na verificação instalada do grafo/retomada. Corrigido hash para usar grafo determinístico em vez de relatórios com telemetria variável. Reconstrução leve do grafo precede verificação de cache; reutiliza arquivo se conteúdo idêntico. Teste de mudança de contadores e diagnóstico de falha adicionados. Nova homologação pendente.

# ESCRIBA 2.4.24 — grafo integrado de evidências (homologação pendente)
- 2.4.23 homologada e publicada (49394926225). Grafo de faces, fontes, linhas, ocorrências, grupos, propostas concorrentes, componentes, padrões e pistas contextuais; fila por categoria com prioridades heurísticas, exclusão de relatórios não produzidos/retomados na execução, cache e exportação. Fila de revisão, não executor autônomo. Sem atribuição semântica. Testes acrescentados.

# ESCRIBA 2.4.23 — contextos de componentes (homologação pendente)
- 2.4.22 homologada e publicada (49387417272). Cruza classes parciais com vizinhos originais contíguos, identidade exata de fonte e caixa, padrões em grupos centrais distintos no treino, formas novas na reserva e 39 permutações de assinaturas por face. Não atravessa lacunas nem altera corpus. Testes e indicadores adicionados.

# ESCRIBA 2.4.22 — combinações espaciais de componentes (homologação pendente)
- 2.4.21 homologada e publicada (49382919630). Reutiliza correspondências gráficas medidas; aprende classes somente em treino por face candidata, rejeita cadeias e exige apoio direto a todos os membros para atribuição na reserva. Investiga arranjos de duas classes no mesmo símbolo e 19 controles de permutação por face. Não atribui significado. Exportação e testes acrescentados.

# ESCRIBA 2.4.21 — componentes gráficos reutilizados (homologação pendente)
- 2.4.20 homologada e publicada (49367893402). As duas execuções 2.4.19 falharam apenas na publicação (HTTP 403); não são releases estáveis. Novo motor de partes em esqueletos: separação por junções, filtro de retas e fragmentos curtos/dominantes, comparação por geometria e dois apoios diretos de outras faces candidatas. Relatório integrado e testes sintéticos. Nenhuma tradução confirmada.

## 2.4.20 — estruturas internas (homologação pendente)
- Descritores de esqueleto por afinamento Zhang-Suen, extremidades, junções e orientações. Comparação interna de símbolos sem família entre faces candidatas distintas, mesmo sem referências externas; não altera agrupamentos. Mantém os critérios anteriores da comparação externa e acrescenta concordância estrutural. Testes sintéticos adicionais. Versão separada para evitar sobrescrever a release 2.4.19. Atualização testada pelo workflow a partir da 2.4.18, última release estável na criação desta revisão.

# ESCRIBA 2.4.19 — referências gráficas externas (homologação pendente)
- 2.4.18 homologada (run 49340182223). Importação local de recortes documentados e protegidos por SHA-256, pasta separada dos scanners, comparação de forma por Dice e distância simétrica de tinta, topologia descritiva, ambiguidades e exportação. Nenhuma referência histórica real incorporada nesta rodada; controles sintéticos não são acervo linguístico. Testes acrescentados.

# ESCRIBA 2.4.18 — hipóteses de escrita (homologação pendente)
- 2.4.17 homologada e publicada (run 49331245468). Novo experimento de duas classes distribucionais por transições (max-cut aproximado, treino/reserva, 99 controles), comparação textual em quatro cenários e registro explícito de hipóteses visual/fonética ainda não testáveis. Nenhum som inferido. Cache, exportação e testes sintéticos acrescentados.

## 2.4.17 — correção da homologação e gramática concorrente
- Homologação anterior (49304947637) falhou no encerramento do teste sintético: conexões SQLite mantinham arquivos temporários abertos no Windows. Fechamento explícito com closing, sem suprimir erros. Quatro cenários de leitura comparados com partição fixa, exclusão de formas repetidas, raízes e afixos candidatos, 19 controles de ordem e cache por conteúdo. Novo teste e verificação instalada. Versão continua 2.4.17 porque a anterior não foi publicada.

# ESCRIBA 2.4.17 — famílias gráficas experimentais (homologação pendente)
- 2.4.16 homologada e publicada (run 49273922783). Duas rodadas seletivas: associação de descritores recuperados e descoberta de famílias sem associação anterior, mínimo três faces candidatas e ligação direta entre todos os membros. Rejeita cadeias e proximidade de grupos originais, cenário separado de leitura e segmentação, cache e exportação. Orçamento explícito de 6000 ocorrências; não é investigação infinita. Testes acrescentados; sem novos resultados reais.

# ESCRIBA 2.4.16 — terceira passagem ORB (homologação pendente)
- 2.4.15 homologada e publicada (run 49229641223); correção posterior de cancelamento incluída nesta versão. Busca intensiva ganha descritores ORB independentes do SIFT e miniaturas em quatro orientações para capturas sem vínculos. Correspondências recíprocas, homografia, distribuição espacial e concordância de tinta rigorosas; apenas equivalência candidata de vistas. Cache separado, controles sintéticos e indicadores. Não forçar 200 faces.

# ESCRIBA 2.4.15 — pistas contextuais (homologação pendente)
- 2.4.14 publicada após aprovação (run 49210265697). Pistas temáticas explícitas, inventário de rótulos ausentes/ambíguos, contraste de padrões gráficos de 1 a 4 unidades com outras faces e reavaliação de âncoras localizadas nos cenários base e alternativo. Nenhum significado atribuído por tema. Cache e exportação separados, testes sintéticos e de instalação acrescentados.

# ESCRIBA 2.4.14 — leitura multivista (homologação pendente)
- Versão 2.4.13 homologada e publicada (run 49202934535). A nova etapa valida máscaras recuperadas, extrai assinatura compatível, procura grupos por dois apoios, mantém conflitos abertos e compara cenários linguísticos com checkpoints. Não altera corpus, não confirma traduções. Testes sintéticos e regressão instalada adicionados.

## 2.4.13 — correção de layout e recuperação multivista
- Logs da 2.4.12 localizaram falha no teste de visibilidade do rodapé de ações após carregar acervo. Rodapé fixo e resumo linguístico com altura limitada; 2.4.13 anterior também falhou na abertura. Nova homologação mantém asserções e amplia diagnóstico. Recuperação de regiões recusadas por duas vistas candidatas alinhadas, máscara consensual e cache separado, exportação sem alterar corpus ou livro. Testes sintéticos acrescentados; ganhos no manuscrito ainda não medidos.

# ESCRIBA 2.4.13 — evidências de execução (homologação pendente)
- Diário por sessão, capturas opcionais da janela própria no Windows no início, etapas, intervalos de cinco minutos e final, limite de 120 tentativas, registro de falhas sem simular prints, arquivo ZIP e índice de hashes exportados. Histórico local preservado. Atualização testada pela última versão estável disponível no início desta alteração (2.4.11). Testes sintéticos acrescentados; captura real em Windows ainda não verificada.

## 2.4.12 — segunda passagem e diagnóstico
- Homologação anterior passou testes, compilação e processamento instalado, mas falhou no teste da biblioteca automática. Prioridade do acervo explicitamente indicado por ESCRIBA_ACERVO corrigida; logs e mensagens de asserção ampliados. Causa exata ainda não confirmada. Busca intensiva ganha segunda passagem SIFT em direção inversa nos pares prioritários negativos, com cache separado e resultados candidatos sem relaxar limiares. Nova homologação necessária.

# ESCRIBA 2.4.12 — investigação intensiva (homologação pendente)
- Comparação exaustiva de pares habilitada por padrão na interface, busca rápida preservada, prioridade aos pares aproximados e cobertura explícita; correção do prefixo de vídeo de 11 caracteres; retomada e inventário diferencial. A comparação não garante agrupamento correto das 200 faces nem tradução. Testes adicionados.

# ESCRIBA 2.4.11 — homologação pendente
- 2.4.10 publicada após restauração do acervo integral, testes de código, atualização, processamento e retomada aprovados. 2.4.11 acrescenta catálogo e revisão manual de desenhos; nova bateria Windows necessária.

## Catálogo gráfico e laboratório de desenho
- Índice de ocorrências e famílias, exemplar candidato e links para o SVG posicional. Editor nativo de máscaras com lápis, borracha, desfazer, comparação com recorte original e histórico exportável. Revisão não promove significado nem sobrescreve o desenho automático. Testes acrescentados.

## Livro digital posicional e rastreio
- Geração SVG/PNG/JSON por face candidata, fundo azul com respingos decorativos, desenho automático por máscara consensual, coordenadas e origem verificadas, índice de cobertura distinto de tradução. Exportação e camada nativa integradas, retomada por face e testes. Ainda sem homologação desta alteração nem medição no manuscrito.

## Recuperação do acervo oficial
- A homologação 2.4.10 passou testes e compilação, mas foi bloqueada pelo manifesto: 871/943 quadros. Recuperados os 72 blobs originais da revisão 52115fed, sem modificar os outros quadros, nem enfraquecer o teste de completude. Nova homologação necessária.

# ESCRIBA 2.4.10 — leitura experimental (homologação pendente)
- Cenário alternativo de variantes, revisão de propostas gráficas e tentativa explícita de substituição provisória sem modificar corpus revisado. Comparação de continuidade e resultados do motor separados; zero traduções confirmadas. Testes acrescentados. Consulte auditoria no laboratório linguístico.

# ESCRIBA 2.4.9 — homologação iniciada
- Primeira homologação interrompida no teste de recuperação: raiz temporária Windows não normalizada antes da verificação de pertencimento. Corrigida a normalização sem relaxar a barreira de caminho; testes de alias e travessia adicionados. Recortes pequenos são rejeitados antes de chamar OpenCV. O teste dos cortes agora exige a melhor alternativa central e mantém as demais como hipóteses, sem impor que todas sejam a mesma posição. Nova execução necessária.
- Integra recuperação de descritores e cortes gráficos concorrentes. Atualização seletiva será verificada a partir da versão publicada 2.4.8 na nova bateria Windows. A versão 2.4.8 passou a homologação anterior e foi publicada; os testes da 2.4.9 ainda precisam concluir. Não há tradução adicional confirmada.

## segmentação gráfica concorrente
- Investiga caixas textuais alongadas horizontalmente com projeções de Otsu e adaptativa gaussiana. Exige concordância global e vales locais nas duas máscaras, tinta e extensão vertical mínimas nas duas metades. Até três cortes alternativos espaçados; original preservado, sem incorporar ao corpus. Resultados detalhados em TEXTOS_PRIORITARIOS.json e resumo no painel, com checkpoint por captura no SQLite existente. Não substitui a segmentação estatística de sequências; ainda não investiga junções de fragmentos, cortes verticais de escrita em coluna ou validação linguística. Testes sintéticos acrescentados; sem homologação ou medição no livro real.

## recuperação de descritores ausentes
- Segunda investigação independente da correlação: caixas textuais amplas sem descritor recebem binarização global de Otsu e adaptativa gaussiana. Consenso mínimo de IoU 0,75, contraste, ocupação e borda são filtros exploratórios, não calibrados. Resultados e motivos de rejeição em TEXTOS_PRIORITARIOS.json; resumo no painel e RELATORIO.json. Cache por captura e caixas no SQLite existente; não altera grupos, corpus, âncoras ou traduções. Testes sintéticos de recuperação, negativos, pausa, isolamento e retomada acrescentados. Sem medição no manuscrito ou homologação desta alteração ainda.

# ESCRIBA 2.4.8
- Correção de homologação: a chave da correlação prioritária ignora somente os contadores de perfis e pares retomados da reconciliação, que não representam mudança de evidência. O teste de regressão simula a alteração desses contadores e exige reutilização; uma mudança de rótulo ainda invalida a chave. A primeira homologação compilou o instalador, passou pela atualização, interface e inferência local, mas falhou na retomada; nova homologação necessária antes da publicação.
- Investigação automática de variantes caligráficas sobre descritores existentes: original, pequenas rotações, inclinações e duas variações moderadas de espessura. Exige duas referências de grupos de faces diferentes da origem, custo máximo e margem sobre grupos concorrentes com suporte duplo.
- Propostas separadas dos grupos originais e do corpus linguístico; não são identificações ou traduções confirmadas. Caixas roxas no leitor, contagem no painel e relatório detalhado em TEXTOS_PRIORITARIOS.json.
- Distância vetorizada otimizada e retomada por alvo no SQLite existente, sem novos BATs. Testes de suporte, ambiguidade, pausa, retomada e exclusão da própria face acrescentados à bateria existente.
- Homologação 2.4.8 acionada com base estável 2.4.6; 2.4.7 ainda em homologação no momento da alteração. Ganhos no manuscrito e GPU física ainda não medidos; leitor 3D pendente.

# ESCRIBA 2.4.7
- Leitor do acervo automático: seleção por caixa, destaque e linhas entre ocorrências gráficas na mesma imagem, navegação para outras ocorrências e registro de pistas semânticas no formato existente. A associação requer confirmação do usuário e verificação SHA-256 da foto. Não confirma tradução. A visualização continua 2D.
- Cache da correlação prioritária final por hash das entradas e versão dos motores; a mudança da reconciliação invalida apenas esse cache. Preservadas as extrações e demais checkpoints.
- Diagnóstico de cobertura: 2.255 componentes agrupados, 2.734 sem grupo e 1.410 quebras espaciais na execução real recebida; são categorias diferentes. Indicadores separados na central.
- Versão 2.4.6 homologada e publicada (inclui inferência real CPU, pacote de IA, biblioteca automática e reparo seletivo); nova homologação 2.4.7 acionada. GPU física, visualização 3D e decifração real ainda pendentes.

# ESCRIBA 2.4.6 — correções de integração e interface
- Auditoria dos relatórios reais: 1.445 linhas, 2.255 unidades agrupadas, 4.144 lacunas, 697 tipos observados, cinco sequências; seis tarefas retomadas e dois bloqueios explícitos (transcrição e âncoras). Nenhuma tradução validada.
- Biblioteca principal passa a exibir o manuscrito automático, referências, vistas, detalhes sem referência e marcações sobre a imagem de referência, sem criar cópias ou afirmar ordem física. Navegação 2D; livro 3D e edição de âncoras ainda pendentes.
- Destino externo persistente, nomes de interface sem Git, avisos distintos de análise completa/linguística, pendências e pausa. Atalho Dados locais abre resultados originais. Sem migração destrutiva de bancos existentes.
- Atualizador localiza executável/versão em disco, evita reinstalação se já atualizado, atualiza no diretório encontrado em modo silencioso com progresso. Instalador nativo pula escolha do diretório existente; download de uma nova release ainda é completo, cópia seletiva local.
- Coletor aberto verifica relatório já exportado, sem copiar banco em uso; coleta completa ainda requer fechar. Corrigido SyntaxError da IA da primeira homologação 2.4.6; nova homologação inclui parser PowerShell e teste da biblioteca após processamento. Três BATs preservados.

# ESCRIBA 2.4.6
- Empacotamento de modelo Qwen2.5-0.5B-Instruct Q4_K_M e runtimes llama.cpp CPU/Vulkan com versões, hashes, licenças e proveniência fixados.
- Inferência local restrita à fila; fallback automático, modo CPU/desativado, registro de backend e tempo.
- Novo autoteste de inferência real no aplicativo instalado como condição de publicação; regressão do fallback e das ações inválidas.
- Três BATs preservados; nenhum modelo ou DLL grande versionado na raiz. 2.4.5 homologada; homologação 2.4.6 acionada. GPU física e tradução real ainda não homologadas.

# ESCRIBA 2.4.5
- Léxico semântico localizado integrado à tarefa de contexto; fila automática de regiões para revisão, busca de sequências e interpretações concorrentes com proveniência.
- Indicadores semânticos e coleta das âncoras/transcrição revisada pelo BAT existente; invalidação seletiva de checkpoints.
- 2.4.4 aprovada em todos os testes automatizados previstos; homologação 2.4.5 acionada. Sem novas traduções confirmadas.

# ESCRIBA 2.4.4
- Investigação de raízes distribucionais no motor gramatical existente, com formas distintas no treino e contextos inéditos na reserva.
- Exclusão de lacunas e de formas repetidas entre partições; evidências rastreáveis e indicador na central.
- Invalidação seletiva do checkpoint gramatical, preservando o restante da investigação.
- 2.4.3 aprovada em todos os testes automatizados previstos; homologação 2.4.4 acionada. Nenhuma tradução nova confirmada.

# ESCRIBA 2.4.3
- Biblioteca offline de cinco amostras literárias históricas, com fontes e proveniência.
- Comparação por janelas de tamanho equivalente; resultado único, sem duplicação do motor de perfis.
- Checkpoint da validação separado para conservar as etapas anteriores; referências locais mantidas.
- 2.4.2 aprovada em todos os testes automatizados previstos; homologação da 2.4.3 acionada. Nenhuma tradução confirmada.

# ESCRIBA 2.4.2
- Sexta tarefa linguística: segmentação concorrente por motivos aprendidos no treino; até três caminhos, cobertura na reserva e 19 controles por permutação.
- Exclusão de linhas duplicadas entre partições e manutenção das lacunas; registro de evidências e limites.
- Corrigida retomada após pausa e limpeza seletiva dos erros das fases reexecutadas.
- Preservados os três BATs e os motores anteriores. Homologação da 2.4.1 concluída; testes da 2.4.2 acionados. Nenhuma tradução confirmada nesta rodada.

# ESCRIBA 2.4.1
- Motor gramatical compartilhado na fila autônoma: três segmentações espaciais, duas orientações, afixos e avaliação em grupos candidatos reservados.
- Cobertura linguística, lacunas e bloqueios na central. Prevenção de consumo de resultados obsoletos quando uma etapa anterior falha.
- Três BATs de usuário e uma compilação oficial Windows. Dados, motores e CLI preservados.
- Homologação da 2.4.0 concluída; testes da 2.4.1 acionados. Nenhuma tradução nova confirmada.

## Mesa de Tradução V3
- Agrupamentos candidatos por faixa selecionada e método visível na lista.
- Comparação real da varredura cega e guiada; nenhuma tradução literal confirmada.

## M8.7y
- Componentes estáveis e relações posicionais entre três tratamentos; comparação opcional por modo com glifos locais.
- 17 regiões reais, 79 componentes, quatro relações posicionais; nenhuma leitura confirmada.

## M8.7x
- Frequência local de curvas e motivos por página distinta; exclusão do par, ponderação por raridade e auditoria de amostras.
- 45 pares reais: 19/SN-B sobe de 4º a 3º; dois controles acima. Nenhuma tradução confirmada.

## M8.7w
- Contraste adaptativo de motivos com tolerância espacial e lacunas de conexão, busca limitada e preservação do resultado estrito.
- 45 pares reais: 12 motivos em três tratamentos, dez envolvendo controles. Sem tradução ou ganho de precisão comprovado.

## M8.7v
- Comparação de motivos por relações espaciais, proporções e extremidades compartilhadas.
- 45 pares reais: apenas um com motivo nos três tratamentos; envolve controle visual. Sem ganho de precisão demonstrado.

## M8.7u
- Decomposição em caminhos espaciais, ciclos e junções; comparação por partes sem atribuição fonética.
- 45 pares reais reavaliados: 41 com correspondências parciais nos três tratamentos, incluindo todos os 30 controles.

## M8.7t
- Isolamento periférico conservador, comparação de quatro representações e relatório auditável.
- Reavaliação das 45 comparações anteriores: não há ganho comprovado de reconhecimento.

## M8.7r
- Auditoria intergrafos por livro, identificação de cópias, divergências e pontes gráficas sem transferência semântica.

# M7 — candidata de distribuição
- Preservados motores M0–M6.
- Índice de membros em conjunto para evitar busca repetitiva no agrupamento.
- Barra principal em linha separada e ações de análise organizadas em grade.
- Corrigido arquivo de instalação Windows com sequências literais de quebra de linha.
- Documentação pública, capturas reais com dados sintéticos e index de download.
- Pendências: 14 telas originais completas, instaladores nativos, Argos, GEP, processamento ocioso, teto rígido de RAM, testes amplos e decifração real.
\n## M7.2\nConsolidação M7.1, controle de fotos complementares, corpus e detector de reflexos integrado à fusão. Veja RELATORIO_M72.md.\n

# M7.3 — Auditoria e cruzamento documental
- Exclusão de diretórios de importação .tmp da lista de páginas, preservando IDs antigos.
- Símbolos sem grupo não entram em frequências ou pares; interrompem sequências.
- Sequências de 2 a 4 grupos dentro da mesma palavra segmentada, suporte mínimo de duas páginas cadastradas, ocorrências rastreáveis.
- Interface: Hipóteses e grafo > Corpus e duplicatas.
- 10.000 cenários aleatórios novos comparados a uma implementação de referência independente; todos passaram.
- 20.000 casos anteriores de geometria/reflexos reexecutados com sucesso.
- 14 scripts de regressão passaram (memória e morfologia inicialmente falharam após filtro excessivamente restritivo; corrigido e repetidos com sucesso).
- Não houve nova análise das fotografias reais, teste visual, tradução confirmada, validação de RAM ou de instaladores. Duplicatas antigas não confirmadas ainda podem inflar o suporte. A segmentação não garante palavras reais.

## M7.4
Agrupamento visual conservador e auditoria do alfabeto global. Ver RELATORIO_M74.md.


## M7.5
Revisão de variantes e contraste temático. Veja RELATORIO_M75.md para testes e limitações.

## M7.6
Gramática experimental: palavras completas, padrões de afixos, posições e pistas fonéticas. Ver RELATORIO_M76.md.

- M7.7: análise geométrica de notações com marcação manual.


# M7.8 — Dicionário experimental
Novo módulo `escriba/dicionario.py` e tela em Hipóteses e grafo → Dicionário e tradução parcial.
Registra sequências de grupos, significado, fonte, peso experimental e estado em SQLite por livro. Histórico preservado; último registro de cada significado prevalece. Tradução parcial só exibe uma leitura explicitamente validada pelo usuário e sem alternativa ativa; caso contrário mostra □. A validação humana não prova tradução. Qualquer alteração de membros de um grupo invalida conservadoramente a assinatura anterior e exige revisão, inclusive a inclusão de exemplares novos. Usa limites provisórios de palavras; não resolve segmentação nem sintaxe.
Teste `teste_dicionario.py`: 10.000 sequências aleatórias de estados e controles específicos de persistência, alteração de grupo, conflito e refutação, aprovados. Não foi executada a regressão integral, nem testada visualmente a tela, nem reprocessado o livro real. Nenhum símbolo real decifrado nesta rodada.


## M7.9
Auditoria integrada: consulte [RELATORIO_M79.md](RELATORIO_M79.md) e `AUDITORIA_M79.json`.


# M8.1 — Segmentação alternativa
Nova opção em Hipóteses e grafo > Segmentação alternativa. Cataloga todos os componentes conectados da máscara de tinta, incluindo microtraços e estruturas grandes; sugere cortes em vales sem executá-los. Salva JSON e imagem de revisão na pasta local da página. Não altera recortes antigos, grupos ou dicionário.
Teste: 10.000 máscaras sintéticas, conservação de pixels e coordenadas; teste adicional de barra contínua. 16 fotografias privadas processadas em orientação automática, escala máxima 1500 px: 28.032 componentes, 24.722 candidatos a texto, 2.381 microtraços, 929 estruturas, 1.559 componentes com cortes candidatos. Conservação da máscara em 16/16. Não equivale a conservação da tinta física nem precisão OCR.
Limitações: sem gabarito real, sem teste visual da janela, sem regressão integral; segmentação alternativa não alimenta automaticamente alfabeto. Nenhuma foto privada incluída.

## M8.2
Atlas visual não destrutivo e catálogo de referências externas.

## M8.3
Comparação de variantes no atlas, sem fusão automática.

## M8.4
Busca entre páginas com limiar inicial 1,25 (ajustável), proporção logarítmica 0,35 e diferença de densidade 0,25. Esses valores são heurísticos, não calibrados. Exclui a página de origem e máscaras exatamente idênticas; fotografias diferentes da mesma página dependem da deduplicação anterior. Mantém até três candidatos por página e o total de correspondências, coordenadas e identificadores. Ausência de máscara não é evidência negativa. A função resumo_tema compara presença por página em conjuntos disjuntos; disponível no código, ainda sem interface temática dedicada. Não atribui leitura. A janela de comparação oferece Buscar em outras paginas. A busca é sequencial e pode bloquear a janela durante a execução em livros grandes.

## M8.5
- Candidatos a emblemas e legendas, relatório local e testes espaciais.

## M8.6 parcial
Comparador de referências fonéticas cadastradas manualmente; teste sintético aprovado.

## M8.6c
Importação local de glifos por fonte e mapa explícito; ver RELATORIO_M86C.md.

## M8.6d
Perfil Alcarin, verificação cmap, correção dos scripts e dependências. Ver RELATORIO_M86D.md.

## M8.7b
Séries diagramáticas, narrativa com marco temporal, candidatos adversos, histórico local e janelas ordinais condicionais.

## M8.7c
Busca multiescala de inscrições, correlação centrada, exclusão heurística de estruturas grandes, alertas de qualidade nativa, zoom isolado e variantes não generativas.

## M8.7d
Reclassificação nativa com quatro máscaras, afinamento, custo estrutural e revisões locais exatas.

## M8.7e
Investigação de partes gráficas e cruzamento de janelas com procedência verificada. Ver M87E_NOTAS.md.

## M8.7f
- Léxico de evidências e correções com persistência SQLite, proveniência por região e bloqueio de transferência semântica entre partes. Veja M87F_NOTAS.md.

## M8.7g
- Contraste por páginas lógicas, revisão explícita e histórico local.
- Reavaliação de até 12 janelas por inscrição.

## M8.7h
- Perfil de orientações e topologia, contraste de janelas e candidatos a marcas, sem inferência de som. Integração ao zoom e séries.

## M8.7i
Recaptura de regiões, identificação manual de páginas e diagnóstico de linhas. Ver M87I_NOTAS.md.


## M8.7j
Consenso de traços em fotografias complementares; veja [notas e limitações](M87J_NOTAS.md).


## M8.7l
Alinhamento narrativo condicional: ver [notas](M87L_NOTAS.md).

## M8.7m
- Inferências contextuais rastreáveis e diagnóstico paralelo da pista final. Veja M87M_NOTAS.md.

## M8.7n
Léxico contextual revisável e relações causais explícitas candidatas. Ver M87N_NOTAS.md.


M8.7o: grafo investigativo tipado, fila de tarefas, deduplicação de ocorrências e revisão de evidências.

## M8.7p — Executor investigativo local
- Pré-análise automática de janelas candidatas, checkpoints SQLite, pausa, retomada e bloqueios explícitos.
- Verificação por hash e execução em thread. Sem inferência linguística automática. Veja M87P_NOTAS.md.

## M8.7q
- Ciclo investigativo incremental, cache por dependências e execução opcional em ociosidade. Veja M87Q_NOTAS.md.


## M8.7s
No Zoom isolado, cadastre regiões; em Investigação → Recorrências entre páginas, selecione e investigue, depois salve os grafos. Veja M87S_NOTAS.md.

## Mesa de Tradução V1
- Fluxo colaborativo de imagem avulsa ou página cadastrada: marcações, varredura, contraste, revisão, traços corrigidos, aprendizado por exemplar e hipóteses revisáveis.
- OCR e tradução local de línguas conhecidas em janela própria. Base M8.7y; não incorpora M8.7z inconclusa.

## Mesa de Tradução V2
- Analisar página/seleção; categorias mistas e indefinidas; qualificação, ajuste de contorno, relações visuais e contexto sem localização; cruzamento por livro e relatório.

## Mesa V4
- Detector complementar de notação gráfica (molduras e barras paralelas candidatas), integrado à mesa. Consulte MESA_TRADUCAO_V4.md.
