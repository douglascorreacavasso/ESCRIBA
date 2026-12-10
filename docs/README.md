# Escriba Desktop — Mesa de Tradução V3 (experimental)

Laboratório local de digitalização, investigação e decifração de escritas. Nenhum símbolo do livro real foi decifrado com segurança.

[Instalação](INSTALACAO.md) · [Tutorial](TUTORIAL.md) · [Arquitetura](ARQUITETURA.md) · [Motores](MOTORES.md) · [Privacidade](PRIVACIDADE.md) · [Testes](TESTES.md) · [Histórico](CHANGELOG.md)

## Mesa de Tradução V3
[Investigação comparativa e varredura por faixa](MESA_TRADUCAO_V3.md).

## M8.7y
[Raízes e modificadores candidatos](M87Y_NOTAS.md).

## M8.7x
[Assinaturas distintivas e frequência local](M87X_NOTAS.md).

## M8.7w
[Reconhecimento adaptativo experimental](M87W_NOTAS.md).

## M8.7v
[Gramática gráfica experimental](M87V_NOTAS.md).

## M8.7u
[Decomposição espacial de traços](M87U_NOTAS.md).

## M8.7t
[Isolamento central e comparação de traços](M87T_NOTAS.md).

## M8.7s
[Recorrências independentes entre páginas](M87S_NOTAS.md).

## M8.7r
[Auditoria intergrafos e revisão de evidências](M87R_NOTAS.md).

## M8.7q
[Ciclo investigativo incremental](M87Q_NOTAS.md).

## M8.7p
[Executor investigativo local e checkpoints](M87P_NOTAS.md).

## M8.7o
[Grafo e fila de investigação](M87O_NOTAS.md).

## M8.7n
[Léxico contextual e relações](M87N_NOTAS.md).

## M8.7m
[Semântica indireta e intenção candidata](M87M_NOTAS.md).

## M8.7l
[Alinhamento narrativo condicional](M87L_NOTAS.md).

## M8.7k
[Biblioteca de exemplares gráficos](M87K_NOTAS.md).

## M7.2
[Relatório de qualidade e corpus](RELATORIO_M72.md).

## Capturas reais da interface M7 (dados sintéticos)

### 01 inicio

![01_inicio](docs/imagens/01_inicio.png)

### 02 paginas

![02_paginas](docs/imagens/02_paginas.png)

### 03 alfabeto

![03_alfabeto](docs/imagens/03_alfabeto.png)

### 04 hipoteses

![04_hipoteses](docs/imagens/04_hipoteses.png)

### 05 estrutura

![05_estrutura](docs/imagens/05_estrutura.png)

### 06 quadros

![06_quadros](docs/imagens/06_quadros.png)

### 07 biblioteca

![07_biblioteca](docs/imagens/07_biblioteca.png)

### 08 morfologia

![08_morfologia](docs/imagens/08_morfologia.png)

### 09 decifracao

![09_decifracao](docs/imagens/09_decifracao.png)

### 10 composicoes

![10_composicoes](docs/imagens/10_composicoes.png)

### 11 ocr

![11_ocr](docs/imagens/11_ocr.png)

### 12 memoria

![12_memoria](docs/imagens/12_memoria.png)

## Histórico das versões anteriores

# Escriba — M2B experimental
Aplicação desktop local. Windows: execute INSTALAR_WINDOWS.bat somente se autorizar a instalação de dependências, depois INICIAR_ESCRIBA.bat. Linux/macOS: Python 3 com Tk instalado, `sh instalar.sh` e `sh iniciar.sh`. A instalação requer internet ou cache pip; a execução não requer rede. Não é instalador nativo.
Dados em PROGRAMA/DADOS/livros; não publique essa pasta. As fotos originais são preservadas como bytes, com SHA-256. Não há acesso ao Nerael, GEP, servidor, PIN ou celular.
A interface usa Tkinter como alternativa provisória ao HTML/pywebview; não implementa as 14 telas completas. Agrupamento experimental por descritor visual; não é tradução automática. O limite de 2 GB não é imposto por mecanismo de sistema; imagens são limitadas e processamento sequencial.
O index.html é destinado ao GitHub Pages; publique junto com downloads/Escriba-PC.zip. Não publique o RAR original, as fotos privadas, caches ou dados de livros.
Auditoria: motor original na foto fornecida: 2130 candidatos, 1,53 s, RSS máximo do processo Python de teste ~310 MiB. Motor integrado com escala reduzida: 1227 candidatos, 71 grupos, ~1,04 s com importação e agrupamento. Sem gabarito não se mede acurácia. Testados importação, agrupamento, leitura, desfazer e deduplicação. GUI compilada, não executada visualmente neste ambiente; instaladores não validados em Windows/macOS/Linux.

M2B: selecione a foto principal e clique em Fotos da página para registrar as complementares. Consulte RELATORIO_M2B.md.


## M2C
Abra uma página e clique em Quadros. Marque elementos e receitas ou aplique o perfil somente à primeira foto vertical de alquimia. Compare original ou fusão. Resultados são experimentais.


# M3A — Biblioteca linguística local
Importação autorizada de TXT UTF-8 até 2 MB, metadados de idioma/escrita/fonte/licença, SHA256, deduplicação de registros idênticos e perfis persistentes. A comparação usa distância de variação total entre faixas de frequência ordenada, invariável à renomeação de símbolos; repetição e entropia são descritas separadamente. Não identifica língua, não inclui modelos ou corpora externos, não traduz. Unicode é contado por pontos de código, não por grafemas completos. Amostra mínima de 100 unidades. A leitura da página usa linhas detectadas e ordem horizontal crescente; demais direções pendentes.
Testes: cinco scripts com código de saída zero (motor, investigação, fotografias, quadros, língua); compilação Python aprovada. Ambiente de subprocesso emitiu aviso alheio ao projeto (artifact_tool warmup); não houve falhas de assert. Interface e instaladores não validados visualmente. Baterias extensas e teto rígido de RAM pendentes.
Uso: aba Hipóteses e grafo > Biblioteca linguística. Importar corpus TXT, agrupar símbolos e comparar página.

## M4B
Na aba Hipóteses e grafo, abra Composições experimentais após marcar os quadros. Consulte RELATORIO_M4B.md.


# M5 — OCR convencional e tradução local
Tesseract externo opcional, encontrado via PATH; idiomas instalados enumerados; OCR TSV com texto, caixas e confiança por palavra; registros JSON versionados por página. Tela em Hipóteses e grafo > OCR e tradução local. Escolha idioma conhecido; OCR não é decifração. Argos Translate opcional: adaptador para pacotes já instalados, destino pt. O Escriba não instala pacotes; instalação manual autorizada. Argos não estava disponível no ambiente de teste; tradução entre idiomas e comportamento offline dessa dependência não foram verificados. A identidade pt foi testada. OCR real em inglês reconheceu HELLO WORLD 123 em imagem sintética. Interface não executada visualmente. Oito scripts anteriores passaram em execução conjunta; novo teste OCR passou em processo separado (a execução conjunta apresentou conflito de cache de módulos do ambiente). Não há exportação pública de textos privados; registros locais apenas. Limite rígido RAM e baterias extensas pendentes.

## M6
Na aba Hipóteses e grafo, abra Memória e grafo e clique Revisar livro após correções. Evidências não alteram automaticamente leituras. Consulte RELATORIO_M6.md.


# M7.3 — Auditoria e cruzamento documental
- Exclusão de diretórios de importação .tmp da lista de páginas, preservando IDs antigos.
- Símbolos sem grupo não entram em frequências ou pares; interrompem sequências.
- Sequências de 2 a 4 grupos dentro da mesma palavra segmentada, suporte mínimo de duas páginas cadastradas, ocorrências rastreáveis.
- Interface: Hipóteses e grafo > Corpus e duplicatas.
- 10.000 cenários aleatórios novos comparados a uma implementação de referência independente; todos passaram.
- 20.000 casos anteriores de geometria/reflexos reexecutados com sucesso.
- 14 scripts de regressão passaram (memória e morfologia inicialmente falharam após filtro excessivamente restritivo; corrigido e repetidos com sucesso).
- Não houve nova análise das fotografias reais, teste visual, tradução confirmada, validação de RAM ou de instaladores. Duplicatas antigas não confirmadas ainda podem inflar o suporte. A segmentação não garante palavras reais.

## Atualização M7.4
Novo agrupamento visual incremental e auditoria do alfabeto. Consulte [relatório M7.4](RELATORIO_M74.md).


## M7.5
Revisão de variantes e contraste temático. Veja RELATORIO_M75.md para testes e limitações.

## M7.6
Nova análise de palavras, afixos e pistas fonéticas. Consulte [RELATORIO_M76.md](RELATORIO_M76.md).

### M7.7 — Partituras e notações
Na aba Hipóteses e grafo, selecione uma página e abra Partituras e notações. Arraste uma caixa por conjunto de notação na imagem de tinta. O motor registra linhas horizontais candidatas, distâncias em pixels e fragmentos; não atribui notas ou frequências. Linhas do caderno podem gerar candidatos falsos. Os originais não são alterados.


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

## M8.6d
[Relatório da versão](RELATORIO_M86D.md).

## M8.7b
[Motor de séries e narrativas contextualizadas](M87B_NOTAS.md).

## M8.7c
[Rastreamento e zoom isolado](M87C_NOTAS.md).

## M8.7d
[Notas e resultados da revisão estrutural](M87D_NOTAS.md).

M8.7e: veja M87E_NOTAS.md para a nova ferramenta de partes gráficas.

## M8.7g
[Contraste semântico entre páginas e reavaliação de raízes](M87G_NOTAS.md).

## M8.7h
[Perfil gráfico e investigação fonética](M87H_NOTAS.md).


## M8.7j
[Consenso de traços entre fotografias](M87J_NOTAS.md).

M8.7q: Investigação > Grafo e fila de investigação > Ciclo automático. Consulte M87Q_NOTAS.md.

### Mesa de Tradução V1
Use **Imagem avulsa** ou **Mesa de tradução** na barra principal. Consulte MESA_TRADUCAO_V1.md para as instruções e limites do fluxo colaborativo.

## Mesa de Tradução V2
Investigação por seleção ou página sem conhecimento linguístico prévio; contexto independente, revisão de contorno e relações visuais, índice local por face e análise contextual. Consulte MESA_TRADUCAO_V2.md.

Mesa V4: use **Notação gráfica** com uma seleção ou sem seleção para investigar molduras e possíveis sinais de igualdade. Revise os candidatos, sem confundir aparência com significado.
