# Backup de candidato independente R10

Este diretório NÃO é uma distribuição completa nem promove R9/main. Servidor `livro3d_local.py` pode servir a bancada isolada em 127.0.0.1:8766; a integração completa depende do candidato local R9, não incluído aqui. Em uma cópia de R9, copie os módulos e aplique `integracao-r9.patch` (a partir da raiz do candidato R9), então use as instruções. Teste native requer variável `ESCRIBA_R9_PIN` para checkout pinado e57ac5c. Provas JSON correspondem à execução local com fixtures sintetizadas pelo próprio teste; não há dados do usuário. Capturas sintéticas existem no pacote local, mas não foram publicadas nesta branch.

# ESCRIBA R10 candidato — Livro manuscrito 3D

Não altera R9 original nem instalação. Cópia isolada para validar no Windows. Sem leitura de livro pessoal, sem migração de perfis.

## Abrir a aplicação integrada
1. Abra PowerShell e execute:
   Set-Location -LiteralPath 'CAMINHO_DO_CANDIDATO_R9_COM_PATCH'
2. Execute:
   python -B revisao_r9.py 'CAMINHO_DO_CHECKOUT_PINADO' --perfil 'perfil-local-R10.sqlite3' --port 8766
3. Abra http://127.0.0.1:8766/ e clique Livro manuscrito 3D, ao final da barra lateral. A porta fixa é importante para o IndexedDB reconhecer o acervo.
4. Adicione uma folha, escolha frente/verso, envie uma imagem por lado. O desenho e o texto original não são alterados (a imagem original é guardada em data URI com hash). Declare ordem pela sequência de folhas.
5. Selecione Página inteira, informe posição, dimensões relativas e lado da dobradiça e adicione a aba. Selecione a aba para cadastrar subaba. Use o controle de abertura e importe as duas faces separadamente. Para consultar, alterne livro aberto/folha, use zoom e orbite com as barras; abra/feche, vire a folha e selecione cada face enfrentada. Pares seguem a ordem: verso anterior e frente seguinte; capa interna quando não há face. O aviso de sobreposição é conservador e só verifica retângulos irmãos em repouso; não é colisão física 3D.
6. O botão OCR português usa o Tesseract instalado, dados por, offline. Resultado experimental separadamente; palavras de confiança abaixo de 80 recebem [?]. A confiança não equivale a acurácia; revise cada linha. Não aplica ao texto original. Digite a transcrição fiel, depois copie e edite a versão ortográfica; a tradução manual é independente.
7. Para adaptar o reconhecedor de glifos, envie recorte isolado de letra, confirme rótulo declarado por você, repita com exemplos variados e teste um recorte nunca ensinado. A distância de Jaccard compara vetores de tinta normalizados; abstenção abaixo de qualidade. Não é HTR completo e não treina modelos de linha ou palavras cursivas. Sem acesso ao acervo, não foi aprendida a letra do Douglas.
8. Salve localmente e exporte backup JSON regularmente. Restauração valida schema, SHA-256, faces, imagens e relações de abas. Use mesmo navegador e porta para retornar ao livro; exporte JSON antes de mudar porta/perfil. Backup contém imagens/texto/amostras de letras, não compartilhe. O perfil SQLite R9 é separado.

## Provas
- python -B prove_livro3d.py : Edge com dados sintéticos; verifica navegação 16 telas antigas, imagens byte a byte, abas e subabas, frente/verso, revisão fiel separada, holdout glifo e abstenção, salvar/reabrir/restaurar íntegro e rejeitar adulteração, OCR Tesseract sintético.
- prova-r10-livro3d.png, prova-r10-livro-aberto.png e prova-r10-livro-aberto-abas.png são capturas reais da prova, não mockup.
- python -B prove_livro3d_native.py: sobe o servidor R9 real com checkout pinado/perfil temporário e usa OCR português na interface; prova-r10-ocr-native.png e prova-r10-native.json. 
- prova-r10-resultados.json inclui contagem e observações. Kaspersky injetou pedidos externos observados no navegador: zero outros pedidos externos e 0 erros JS. Não se declara zero rede. Antivirus não foi alterado/desativado.
- Dados sintéticos não representam validação dos livros do usuário. Nenhuma validação 100%; nenhum instalador, auto-update, publicação, WebGL, simulação de colisão, treinamento HTR integral ou tradução automática novos nesta rodada.

## Para digitalizar os livros reais posteriormente
Fornecer apenas o diretório escolhido pelo usuário (ou importar manualmente), uma foto por lado por folha, fotos de cada aba fechada e aberta (duas faces, posição/dobradiça), desenhos no enquadramento original e pelo menos 20–50 exemplos revisados de letras/frases cursivas variados para medir futuros modelos HTR. Nenhuma pasta pessoal foi varrida, nenhum modelo externo será treinado com dados privados sem autorização.