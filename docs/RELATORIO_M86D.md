# M8.6d — perfil Alcarin e importação local robusta

- Perfil Alcarin com 15 letras, 30 registros de modo, 10 códigos de marcas cadastrados para inspeção (marcas ainda não importadas).
- Verificação de nome interno e cobertura do cmap; não constitui autenticação criptográfica da fonte.
- Importador genérico usa cmap e recusa código ausente, sem depender de desenho .notdef.
- Corrigidos caracteres literais de nova linha em requirements.txt e scripts shell; nova dependência fonttools.
- Fonte e imagens particulares não distribuídas. Sem downloads automáticos.
- Atlas: botão Importar Alcarin; selecione arquivo TTF/OTF obtido do autor em https://github.com/Tosche/Alcarin-Tengwar .
- Origem da codificação: https://github.com/Tosche/Alcarin-Tengwar/tree/main/Character%20mapping ; conferência https://github.com/alexsasharegan/shavian2tengwar/blob/main/spec/encodings/alcarin.md .
- 4 scripts aprovados (incluindo 10.000 casos anteriores de comparação); 76 arquivos Python compilados; validação sintática de dependências e shell.
- Teste Alcarin realizado apenas com fixture latina remapeada temporária. Não é uma fonte autêntica. Não houve teste com fotos, interface visual, instalador real ou regressão integral. Zero leituras do caderno confirmadas.
