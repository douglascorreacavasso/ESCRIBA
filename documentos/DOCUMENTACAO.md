# ESCRIBA — documentação

**Idealização e desenvolvimento:** Douglas Corrêa Cavasso
*Desenvolvido com apoio de ferramentas de inteligência artificial.*

## Apresentação

Compilações e testes · Instaladores quando publicados

Feche o programa, atualize o clone e execute COLETARRESULTADOSLOCAIS.bat. A coleta verifica os locais conhecidos do ESCRIBA, copia relatórios, revisões, bancos fechados e descritores de pesquisa para TREINAMENTO/RESULTADOSINVESTIGACAO, registra hashes e abre a pasta. Revise antes de publicar. Nenhum push automático é feito. Consulte Instalação e recuperação.

Nova identidade editorial de manuscritos, painel de investigação, aviso final sonoro e visual, exportação de relatórios e fase experimental de correlação de sequências gráficas entre faces candidatas. A publicação da versão compilada é condicionada aos testes do workflow Windows. Nenhuma tradução de escrita desconhecida é confirmada apenas pela semelhança visual.

## Recursos

- Analisar fotografias avulsas e livros, marcar e corrigir símbolos sem conhecer sua leitura.
- Investigar alfabetos, recorrências, hipóteses fonéticas e semânticas; permitir objeções e ligações manuais.
- Executar OCR e tradução local com modelos compatíveis.
- Distribuir instaladores desktop para Windows x64, macOS Intel/Apple Silicon e Linux.
- Baixe o instalador .exe na publicação oficial ou use INSTALARWINDOWS.bat, que baixa e verifica o SHA-256 do instalador nativo.
- Apenas três BATs na raiz: INSTALARWINDOWS.bat, INICIARESCRIBA.bat e COLETARRESULTADOSLOCAIS.bat. Desenvolvimento e CLI estão documentados em INSTALACAO.md.
- OCR e tradução de idiomas conhecidos ainda dependem de Tesseract/Argos e modelos opcionais. Sem evidência linguística, a investigação mantém as hipóteses em aberto.

## Estrutura do repositório

- `.gitattributes`
- `.github`
- `.gitignore`
- `AUDITORIA_M79.json`
- `AUDITORIA_M81.json`
- `COLETAR_RESULTADOS_LOCAIS.bat`
- `INICIAR_ESCRIBA.bat`
- `INSTALACAO.md`
- `INSTALAR_WINDOWS.bat`
- `PROGRAMA`
- `README.md`
- `RESULTADOS_INVESTIGACAO`
- `TREINAMENTO`
- `docs`
- `documentos`
- `index.html`
- `iniciar.sh`
- `instalar.sh`

## Como executar

Ver README do repositório.

## Estado da documentação

Esta página foi montada a partir dos arquivos que já existiam no projeto
(README.md, readme.md, DESENHO.md, INDICE.md, ARQUITETURA.md, MANUAL.md, INSTALACAO.md, MANUAL_DO_PROTOTIPO.md). O que ainda falta para a entrega completa, segundo o protocolo:
instaladores compilados para Windows, Linux e macOS, testes de instalação em
ambiente limpo, relatório de homologação e capturas revisadas.
