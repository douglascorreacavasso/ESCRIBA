# ESCRIBA — instalação e recuperação de pesquisas

## Windows x64

Use o instalador oficial em [Releases](https://github.com/douglascorreacavasso/ESCRIBA/releases), ou execute `INSTALAR_WINDOWS.bat` na raiz do clone atualizado. O inicializador consulta a versão estável disponível, abre a instalação atual se já estiver atualizada e reutiliza o instalador verificado em cache. O instalador nativo detecta a versão anterior, preserva a pasta instalada e copia somente arquivos novos ou diferentes. O download de uma nova versão ainda é completo, não um pacote diferencial de rede.

O acervo oficial de 1.006 imagens acompanha as versões Windows desde 2.2. Os resultados locais são preservados em `_ESCRIBA_RETROATIVO` junto da base selecionada; o programa instalado também pode usar `%LOCALAPPDATA%/ESCRIBA/ACERVO_OFICIAL` ou `ACERVO`.

## Recuperar resultados já processados

1. Feche o ESCRIBA, inclusive o investigador independente.
2. Atualize o clone e execute **COLETAR_RESULTADOS_LOCAIS.bat** na raiz.
3. O coletor procura o acervo oficial, acervo local, clone, dados de livros e instalações anteriores conhecidas. Copia relatórios, bancos fechados, revisões e descritores de pesquisa para `TREINAMENTO/RESULTADOS_INVESTIGACAO/`, separados por origem. Arquivos acima de 90 MB são divididos em partes de até 64 MiB; o manifesto registra a ordem e SHA-256 original. Bancos com WAL pendente não são copiados; a origem fica intacta. Nenhuma DLL, ambiente Python, cache de instalação ou credencial identificada pelo nome é coletada.
4. Revise a exportação antes de fazer Commit e Push no GitHub Desktop. O repositório é público. O coletor não envia nada sozinho.
5. Se utilizou outra pasta de acervo, execute `COLETAR_RESULTADOS_LOCAIS.bat -OrigemExtra "D:\MinhaBase"`.

## Investigação integrada (2.4.1)

A interface de investigação incorpora tema editorial, indicadores, histórico de execução, aviso sonoro e mensagem final. O botão Continuar pesquisa linguística usa os JSON já produzidos para buscar recorrências de sequências gráficas em referências de faces candidatas, sem refazer a extração. A execução completa também inclui essa fase. Relatórios são exportados ao clone reconhecido, quando existente; o botão Exportar permite escolher outro clone. O BAT recupera adicionalmente os bancos e descritores locais. As correlações são hipóteses posicionais, não traduções certificadas.

Na raiz existem somente três BATs de usuário: instalar/atualizar, iniciar e coletar resultados. Os antigos atalhos e compilação separada foram removidos, sem eliminar os motores ou o CLI.

## Desenvolvimento Windows

Dentro de PROGRAMA: `py -3 -m venv .venv`, `.venv\Scripts\python.exe -m pip install -r requirements.txt`, `.venv\Scripts\python.exe main.py`. CLI: `.venv\Scripts\python.exe retroativo_main.py --pasta D:\Manuscrito`. Publicação explícita de fontes autorizadas via Git autenticado: `.venv\Scripts\python.exe popular_acervo.py --publicar`. A distribuição oficial usa windows-release.yml.

## Linux/macOS

Os scripts existentes `instalar.sh` e `iniciar.sh` são modo fonte e exigem Python/Tk/venv. Não são instaladores nativos homologados. Tesseract, Argos Translate e pacotes linguísticos opcionais continuam externos. Não execute diretamente de um ZIP.

## IA local a partir da distribuição 2.4.6

Após a homologação e publicação da 2.4.6, o mesmo INSTALAR_WINDOWS.bat instalará a distribuição completa, incluindo modelo Qwen2.5-0.5B-Instruct Q4_K_M e runtimes CPU/Vulkan. Não é necessário baixar o modelo separadamente nem possuir chave. O instalador fica maior; os arquivos iguais continuam preservados na atualização. Na pasta %LOCALAPPDATA%/ESCRIBA/IA_LOCAL, config.json opcional com {"modo":"cpu"} força CPU; {"modo":"desativado"} mantém apenas o planejador determinístico; modo auto (padrão) tenta Vulkan e fallback. A GPU requer driver Vulkan compatível e ainda não foi homologada em hardware físico. O modelo planeja tarefas; não traduz automaticamente uma escrita desconhecida. Consulte TESTE-IA-LOCAL.json na release publicada para comprovação da inferência CPU.

## Correções de uso da 2.4.6 (quando homologada)

O atualizador identifica ESCRIBA.exe e versao.json mesmo quando InstallLocation está ausente. Se a versão instalada for a mesma, abre sem reinstalar; caso seja mais antiga, fecha-se o programa e atualiza-se o mesmo diretório, sem escolher destino outra vez. A nova release ainda é baixada integralmente, a cópia no disco é incremental. No laboratório, Manuscrito investigado aparece automaticamente quando existem resultados; as listas são grupos candidatos e detalhes, não páginas físicas validadas. Dados locais abre a pasta original de pesquisa. Na central, Escolher destino permite uma pasta externa, guardada em CONFIGURACAO/preferencias.json no diretório de dados do usuário. O botão Exportar resultados e a finalização automática escrevem nela. Com o ESCRIBA aberto, o BAT de coleta apenas verifica relatório já exportado no clone; para recuperar bancos, feche o aplicativo. Não publique dados sem revisão. O livro 3D e a migração física das pastas ainda não foram implementados.
