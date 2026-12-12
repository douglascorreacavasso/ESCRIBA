# Investigador automático retroativo — V1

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
