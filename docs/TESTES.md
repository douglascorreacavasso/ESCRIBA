# Testes M7

Execução independente dos dez scripts com PYTHONPATH=PROGRAMA. Todos retornaram 0; houve aviso de inicialização de biblioteca externa do ambiente de testes, sem falha dos asserts.

| Script | Saída | Tempo (s) |
|---|---:|---:|
| teste_decifracao.py | 0 | 6.2 |
| teste_fotografias.py | 0 | 7.63 |
| teste_investigacao.py | 0 | 4.75 |
| teste_lingua.py | 0 | 4.79 |
| teste_memoria.py | 0 | 4.37 |
| teste_morfologia.py | 0 | 4.28 |
| teste_motor.py | 0 | 4.73 |
| teste_ocr.py | 0 | 4.81 |
| teste_quadros.py | 0 | 5.02 |
| teste_semantica.py | 0 | 4.87 |

OCR real: HELLO WORLD 123. Interface aberta em display virtual Linux, 12 capturas, sem teste manual completo. Argos, instalação em sistemas reais, teto rígido 2 GB e 700 mil cenários não validados.
\n# M7.2 — Qualidade visual e corpus documental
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


# M7.3 — Auditoria e cruzamento documental
- Exclusão de diretórios de importação .tmp da lista de páginas, preservando IDs antigos.
- Símbolos sem grupo não entram em frequências ou pares; interrompem sequências.
- Sequências de 2 a 4 grupos dentro da mesma palavra segmentada, suporte mínimo de duas páginas cadastradas, ocorrências rastreáveis.
- Interface: Hipóteses e grafo > Corpus e duplicatas.
- 10.000 cenários aleatórios novos comparados a uma implementação de referência independente; todos passaram.
- 20.000 casos anteriores de geometria/reflexos reexecutados com sucesso.
- 14 scripts de regressão passaram (memória e morfologia inicialmente falharam após filtro excessivamente restritivo; corrigido e repetidos com sucesso).
- Não houve nova análise das fotografias reais, teste visual, tradução confirmada, validação de RAM ou de instaladores. Duplicatas antigas não confirmadas ainda podem inflar o suporte. A segmentação não garante palavras reais.

M7.4: 15 scripts aprovados; 40.000 casos controlados acumulados na regressão. Ver RELATORIO_M74.md para limites.


## M7.5
Revisão de variantes e contraste temático. Veja RELATORIO_M75.md para testes e limitações.

M7.6: 10.000 cenários sintéticos em `PROGRAMA/testes/teste_gramatica.py` aprovados; compilação aprovada. Regressão integral pendente.

M7.7: execute `PYTHONPATH=. python testes/teste_notacao.py` a partir de PROGRAMA (Linux/macOS).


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

## M8.7d
M8.7d: 1.000 novos casos de invariantes, 1.000 de rastreamento, 1.000 de zoom, 1.000 de emblemas, testes de narrativa e abertura da janela sob Xvfb. Não houve regressão integral.


## M8.7j
Consenso de traços em fotografias complementares; veja [notas e limitações](M87J_NOTAS.md).


## M8.7l
Alinhamento narrativo condicional: ver [notas](M87L_NOTAS.md).

## M8.7m
- 1.000 controles semânticos novos; 1.000 alinhamentos anteriores; teste narrativo e persistência aprovados.


M8.7o: `teste_grafo_investigativo.py` (1.000 casos), `teste_interface_grafo_investigativo.py` (Tk), regressão de contraste, conceitos e alinhamento.
