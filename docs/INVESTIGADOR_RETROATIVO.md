# Investigador automático retroativo — V2

Módulo local complementar. Não substitui o ESCRIBA nem transforma hipóteses em traduções.

## Como usar (Windows)

1. Atualize o repositório existente. Instale as dependências pelo instalador de desenvolvimento já presente, se necessário (`INSTALAR_WINDOWS.bat`).
2. Abra `INICIAR_INVESTIGACAO_AUTOMATICA.bat` ou o menu Investigação → Executar investigação automática completa.
3. Selecione a pasta que contém as fotografias, vídeos e/ou os livros locais (`PROGRAMA/DADOS/livros`). Não selecione a pasta inteira de downloads. Clique em **Executar tudo / retomar** uma vez. Mantenha o computador ligado; a investigação continua sem intervenção até esgotar as tarefas automáticas.
4. O intervalo padrão de amostragem de vídeo é 2 segundos, ajustável de 0,25 a 60 segundos. Fotografias são varridas individualmente; quadros amostrados não são inventário de faces.
5. Pausar ou fechar interrompe após a operação corrente. Reabrir na mesma pasta reutiliza os resultados de capturas por hash, quadro e versão. A busca aproximada de recorrências é reconstruída; não possui checkpoint por par nesta versão. Em caso de encerramento abrupto, o SQLite preserva as transações concluídas.

Para gerar um executável Windows com PyInstaller na própria máquina, execute `COMPILAR_INVESTIGACAO_WINDOWS.bat`. O resultado esperado, se a compilação e o teste inicial forem bem-sucedidos, é `PROGRAMA/dist/ESCRIBA_Investigador/ESCRIBA_Investigador.exe`, junto de suas dependências. Copie a pasta inteira. **Não é um binário já compilado ou homologado.** O inicializador também funciona com o Python/venv existente.

## O que executa

- Inventário recursivo, hashes SHA-256, eliminação de duplicatas exatas, recuperação de imagens originais dos livros e amostragem de vídeos.
- Mesa de tradução (segmentação candidata e assinatura), qualidade de imagem, detector de notação visual.
- Busca aproximada de recorrências entre arquivos de origem distintos (até 24 descritores de componentes por captura; até três candidatos por consulta, não todas as combinações).
- Reconstrução dos grafos a partir dos léxicos locais existentes e alinhamentos compatíveis; execução de blocos sucessivos de até 100 tarefas, usando os checkpoints do Ciclo. Tarefas que exigem evidência humana são explicitamente sinalizadas.
- Relatórios locais na subpasta `_ESCRIBA_RETROATIVO`: `RELATORIO.json`, `capturas.json`, `recorrencias.json`, `grafos.json` e `checkpoint.sqlite3`. Não há envio pela rede. As imagens originais não são modificadas. O ciclo usa sua base SQLite já existente.
- CLI: `INICIAR_INVESTIGACAO_AUTOMATICA.bat --pasta "D:\Manuscrito" --intervalo 2`. Use `--repetir-erros` somente para repetir tarefas que falharam.

## Limitações

O modo executa a pipeline acima, não reproduz automaticamente as 71 análises manuais anteriores nem todos os motores do repositório. Os relatórios históricos continuam preservados. Não importa automaticamente os anexos do ChatGPT. Exige o acervo original disponível na pasta escolhida; filmes podem precisar de amostragem menor ou de fotografias de páginas que não ficaram nítidas. Não identifica faces únicas por si só, não valida relações semânticas ou fonéticas e não executa um LLM local. Não há garantia de tradução completa; o critério de parada é esgotamento de tarefas computáveis. A GUI, o empacotamento Windows e a integração integral com bancos léxicos reais ainda requerem homologação. Esta versão usa CPU/OpenCV.

## Verificação desta entrega

Teste local do orquestrador com funções recuperadas dos módulos de mesa, qualidade e notação: três fotos reais, três quadros reais em vídeo curto de teste, um arquivo duplicado e um inválido. Seis capturas processadas, um erro controlado, duplicata ignorada, 135 descritores, 405 pares candidatos. Retomada reutilizou sete registros incluindo o erro; repetição de erros reutilizou seis. Fontes preservadas por hash. Fluxo de 205 tarefas de grafo testado com um double de teste (100+100+5), **não** validação do motor integrado com um banco de investigação real. Sintaxe dos dois novos módulos verificada em Python. Nenhuma tradução confirmada.


## V2 — Reconciliação de faces e base embutida

A localização padrão é `TREINAMENTO/ACERVO/` (subpastas `PROCESSAR/QUADROS`, `PROCESSAR/FOTOS_ORIGINAIS` e `RESERVA`). Ao abrir `CONTINUAR_ANALISE.bat` ou a opção do menu Investigação, a base é detectada automaticamente quando há imagens. Clique **Iniciar / continuar análise** uma vez. A ordem é: indexar as capturas; reconciliar vistas e detalhes candidatos; executar o motor de investigação, priorizando as referências; cruzar símbolos e esgotar as filas locais. A saída permanece em `_ESCRIBA_RETROATIVO`.

A reconciliação usa SIFT, busca aproximada de candidatos, homografia do motor de fotografias, cobertura espacial e correlação dos detalhes de tinta. As vistas são associadas diretamente à referência, sem fusão por cadeia transitiva. Detalhes ambíguos e conflitos são preservados. Os descritores e comparações já calculados são retomados por hash. As 200 faces são uma meta conhecida, não um total imposto ao algoritmo. O relatório `RECONCILIACAO_FACES.json` distingue grupos candidatos, números observados, revisões explícitas, duplicatas, detalhes sem referência e erros. Não infere frente/verso nem ordem quando faltam evidências. Uma revisão opcional `REVISOES_FACES.json` na raiz da base contém uma lista de objetos `{"sha256":"...","face":"F001","ordem":1}`. A ordem é opcional; só registros revisados contam como faces confirmadas. Os rótulos visuais de investigações anteriores estão em `TREINAMENTO/ancoras_faces.json`.

O corpus preparado anteriormente contém 1.006 imagens (978 prioritárias e 28 de reserva). **O autor autorizou expressamente a publicação pública. Os arquivos binários ainda não estão no GitHub.** Não há transferência direta do ZIP de 80 MB por esta conexão e o ambiente de execução não resolve os hosts do GitHub. Para não exigir o download separado do ZIP, há uma alternativa de primeira preparação: em um clone atualizado e autenticado do ESCRIBA, execute `PUBLICAR_ACERVO_E_CONTINUAR.bat`, selecione somente a pasta dos vídeos e fotografias originais que já possui. O programa extrai quadros, organiza a base, verifica hashes, publica somente o acervo no repositório oficial sem force-push e abre o investigador. Requer Git e o ambiente Python do ESCRIBA instalado; FFmpeg é opcional (OpenCV é o fallback). A quantidade produzida localmente pode diferir da seleção anterior. Se o push falhar, o acervo local é preservado, mas a publicação deve ser verificada. Depois da publicação, nos clones com o acervo basta `CONTINUAR_ANALISE.bat`.

A V2 continua experimental. Reconciliar capturas não equivale a traduzir o manuscrito; a busca de pares é aproximada. O motor pode parar por falta de evidência, deixando pendências explícitas. A compilação e os testes da V2 são separados dos resultados homologados anteriormente na V1.
