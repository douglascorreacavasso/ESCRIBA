# ESCRIBA — Desktop

**Desenvolvido por Douglas Corrêa Cavasso.** Aplicativo desktop para tradução de idiomas conhecidos e investigação colaborativa de escritas desconhecidas. Não é uma aplicação de navegador ou celular.

## Estado do repositório

A distribuição Windows 2.2.1 usa um instalador gráfico nativo e o aplicativo desktop completo, com runtime incorporado. Consulte a publicação oficial em Releases; não confunda os scripts de desenvolvimento com a instalação final. O acervo oficial de 1.006 imagens já está no GitHub e incluído no instalador desde a versão 2.2. O manuscrito deste projeto foi expressamente autorizado pelo autor para publicação pública em 12/12/2026. A autorização se limita ao acervo do manuscrito; outras bases privadas permanecem locais.

## Objetivos

- Analisar fotografias avulsas e livros, marcar e corrigir símbolos sem conhecer sua leitura.
- Investigar alfabetos, recorrências, hipóteses fonéticas e semânticas; permitir objeções e ligações manuais.
- Executar OCR e tradução local com modelos compatíveis.
- Distribuir instaladores desktop para Windows x64, macOS Intel/Apple Silicon e Linux.

[Compilações e testes](../../actions) · [Instaladores quando publicados](../../releases)

## Investigação contínua do manuscrito

Use `CONTINUAR_ANALISE.bat` (ou Investigação → Executar investigação automática completa). O programa procura `TREINAMENTO/ACERVO/PROCESSAR` e processa as etapas de reconciliação de faces, análise de capturas e filas existentes, com checkpoints. O acervo oficial está disponível e é detectado automaticamente. A alternativa local, `PUBLICAR_ACERVO_E_CONTINUAR.bat`, usa os vídeos e fotos já no seu computador e Git autenticado. Consulte [Investigador retroativo](docs/INVESTIGADOR_RETROATIVO.md).

## Instalação Windows (x64)

- Baixe o instalador `.exe` na [publicação oficial](../../releases) ou use `INSTALAR_WINDOWS.bat`, que baixa e verifica o SHA-256 do instalador nativo.
- Ao finalizar, mantenha marcada a opção Abrir ESCRIBA. Use o atalho da área de trabalho ou menu Iniciar nas próximas sessões. Não é necessário instalar Python, pip ou OpenCV manualmente para a versão compilada.
- Na tela principal, clique no botão **CONTINUAR ANÁLISE**. Se a pasta padrão ainda não tiver o manuscrito, clique em **Preparar acervo de fotos/vídeos** e selecione a pasta original; a preparação é local e inicia a análise em seguida. Também é possível escolher uma base existente.
- Dados do usuário permanecem fora dos arquivos do programa instalado. A versão instalada tenta reaproveitar a pasta de dados anterior no clone padrão. Logs: `%LOCALAPPDATA%\ESCRIBA\logs`.
- `INSTALAR_AMBIENTE_DESENVOLVIMENTO.bat` é reservado ao desenvolvimento, não é o instalador nativo. Os demais inicializadores antigos apontam para o aplicativo instalado.
- OCR e tradução de idiomas conhecidos ainda dependem de Tesseract/Argos e modelos opcionais. Sem evidência linguística, a investigação mantém as hipóteses em aberto.

## Recuperação dos resultados locais

Feche o programa, atualize o clone e execute **`COLETAR_RESULTADOS_LOCAIS.bat`**. A coleta verifica os locais conhecidos do ESCRIBA, copia relatórios, revisões, bancos fechados e descritores de pesquisa para `TREINAMENTO/RESULTADOS_INVESTIGACAO`, registra hashes e abre a pasta. Revise antes de publicar. Nenhum push automático é feito. Consulte [Instalação e recuperação](INSTALACAO.md).

## Evolução 2.3

Nova identidade editorial de manuscritos, painel de investigação, aviso final sonoro e visual, exportação de relatórios e fase experimental de correlação de sequências gráficas entre faces candidatas. A publicação da versão compilada é condicionada aos testes do workflow Windows. Nenhuma tradução de escrita desconhecida é confirmada apenas pela semelhança visual.
