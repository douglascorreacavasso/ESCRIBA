# ESCRIBA — Desktop

**Desenvolvido por Douglas Corrêa Cavasso.** Aplicativo desktop para tradução de idiomas conhecidos e investigação colaborativa de escritas desconhecidas. Não é uma aplicação de navegador ou celular.

## Estado do repositório

Repositório inicializado para receber a base completa V9 e o histórico único. A transferência integral do código, ícones e capturas ainda está pendente; esta página não oferece um instalador pronto. A compilação nativa e os testes de instalação serão registrados no GitHub Actions. O manuscrito deste projeto foi expressamente autorizado pelo autor para publicação pública em 12/12/2026. A autorização se limita ao acervo do manuscrito; outras bases privadas permanecem locais.

## Objetivos

- Analisar fotografias avulsas e livros, marcar e corrigir símbolos sem conhecer sua leitura.
- Investigar alfabetos, recorrências, hipóteses fonéticas e semânticas; permitir objeções e ligações manuais.
- Executar OCR e tradução local com modelos compatíveis.
- Distribuir instaladores desktop para Windows x64, macOS Intel/Apple Silicon e Linux.

[Compilações e testes](../../actions) · [Instaladores quando publicados](../../releases)

## Investigação contínua do manuscrito

Use `CONTINUAR_ANALISE.bat` (ou Investigação → Executar investigação automática completa). O programa procura `TREINAMENTO/ACERVO/PROCESSAR` e processa as etapas de reconciliação de faces, análise de capturas e filas existentes, com checkpoints. A publicação dos binários preparados ainda está pendente; o manifesto não equivale às imagens. A alternativa local, `PUBLICAR_ACERVO_E_CONTINUAR.bat`, usa os vídeos e fotos já no seu computador e Git autenticado. Consulte [Investigador retroativo](docs/INVESTIGADOR_RETROATIVO.md).
