# ESCRIBA — R11 candidato: aprendizagem local de palavras cursivas em linhas

**Experimental, sem instalação ou promoção de R10/main.** Não há modelo de HTR licenciado instalado e validado para esta tarefa; o Tesseract português anterior continua como OCR separado, não como leitura integral de manuscritos. O novo módulo aprende vocabulário fechado a partir de correções explícitas; não é uma rede neural de HTR e não aprende automaticamente a escrita de uma pessoa.

## Uso
Em uma cópia do candidato R10, substitua os arquivos livro3d.html, livro3d.js, livro3d.css, livro3d_local.py e adicione htr-core.js, htr-ui.js. Aplique integracao-r10-r11.patch na raiz da cópia (apenas extensão da allowlist do servidor R9 real). Use o perfil e porta novos para não substituir dados existentes:
```powershell
python -B revisao_r9.py 'CAMINHO_CHECKOUT_PIN_ESCRIBA' --perfil 'perfil-local-R11.sqlite3' --port 8768
```
Abra http://127.0.0.1:8768 e selecione Livro manuscrito 3D. Em 06B, importe uma imagem **de uma única linha recortada**, fundo claro, palavras claramente espaçadas, sem pontuação; recortes de 2400×500 px no máximo. Confira caixas numeradas. Digite as palavras exatamente como escritas, uma por espaço, e confirme a correção explicitamente. Não inclua [?] como rótulo. Limite 50 linhas/160 palavras; são necessários ao menos dois exemplos do mesmo rótulo e um rival para sugerir. Use uma linha inédita para testar. [?] sinaliza abstenção; todas as sugestões requerem revisão visual. Nada é aplicado automaticamente às versões fiel, revisada e traduzida. HTR não substitui os glifos isolados R10.

A imagem do livro e seus desenhos, abas e dimensões permanecem independentes; o perfil guarda somente hash da linha, rótulos e descritores de tinta, **não a imagem de treino**. O backup ainda contém a imagem do livro e pode revelar conteúdo privado; não compartilhe o backup. Não subir dados pessoais para a rede. O perfil salva dentro do livro somente quando você solicita salvar/exportar. Use porta e perfil consistentes e backup antes de mudanças. Restaurar R10 sem campo HTR é permitido.

## Provas
No Windows, com Python + Pillow + Playwright + Edge e Tesseract por para regressão, use fontes instaladas Segoe Script e Freehand521 BT; não redistribuímos as fontes. Defina `ESCRIBA_R9_PIN` com o caminho do checkout e57ac5c e execute `python -B prove_htr_r11.py` na cópia R11. O teste fabrica todos os recortes com rótulos autorais sintéticos, recortes diferentes de linhas separadas, não lê livros privados nem envia requisições externas permitidas. Provas antigas R10 também foram reexecutadas nessa cópia. 

- 11/11 controles reais do novo fluxo, incluindo correção inválida/duplicata, hash de backup, restore inválido mesmo com SHA recalculado, reabertura, preservação byte a byte da imagem original e dos textos/aba.
- V0: 9/9 palavras conhecidas, 3/3 desconhecidas recusadas, mas 5/12 falsos aceites em palavras sem diacríticos. Rejeitado.
- V1: componente conectado bloqueou 12/12 negativos anteriores, mas novo desafio 1/12 falsos aceites (`lívro` sugeriu `livro`); reprovado.
- V2: 14 linhas confirmadas/42 amostras, 21 palavras distintas. Regressão 9/9 conhecidas e 3/3 desconhecidas; desafio anterior 12/12 recusadas; nova reserva anterior 12/12 conhecidas, 12/12 variantes recusadas. Reserva inédita final 18/18 conhecidas, 18/18 variantes com acentos removidos/adicionados recusadas. São dois estilos tipográficos já representados no treino, com tamanho, posição, cor/fundo e sequência diferentes. Não constituem escritores independentes; não servem como garantia de leitura fiel de manuscritos reais.
- R10: 27/27 regressão UI + OCR em servidor real com 4 palavras; 33 tentativas Kaspersky observadas na regressão, zero outras, zero erro JS. Novo teste isolado R11 bloqueou 3 tentativas externas (antivírus) e não autorizou rede externa.
- A gate de desempenho do teste sintético passou após as contraprovas; **não promover como HTR integral**. Próximo gate: livro real somente com recortes e rótulos autorizados, separar por páginas/linhas/escritores, comparador de caracteres e palavras com CER/WER, negativos com desenhos, confiança calibrada e abstenção.
- Sem modelo neural baixado, sem OCR livre de palavras novas, sem geração de manuscritos, sem prova física de colisão 3D.

Arquivos JSON registram as três rodadas. Capturas reais são sintéticas e estão no pacote local; não publicamos imagens/fontes de terceiros, dados privados ou perfis do navegador.

