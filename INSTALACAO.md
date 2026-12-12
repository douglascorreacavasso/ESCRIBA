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

## Versão 2.3

A interface de investigação incorpora tema editorial, indicadores, histórico de execução, aviso sonoro e mensagem final. O botão Aprofundar resultados existentes usa os JSON já produzidos para buscar recorrências de sequências gráficas em referências de faces candidatas, sem refazer a extração. A execução completa também inclui essa fase. Relatórios são exportados ao clone reconhecido, quando existente; o botão Exportar permite escolher outro clone. O BAT recupera adicionalmente os bancos e descritores locais. As correlações são hipóteses posicionais, não traduções certificadas.

## Linux/macOS

Os scripts existentes `instalar.sh` e `iniciar.sh` são modo fonte e exigem Python/Tk/venv. Não são instaladores nativos homologados. Tesseract, Argos Translate e pacotes linguísticos opcionais continuam externos. Não execute diretamente de um ZIP.
