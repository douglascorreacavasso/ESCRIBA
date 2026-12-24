# ESCRIBA R17 — separação de textos e proveniência OCR (candidata)
- R16 baseline: 17/18 verificações concluídas. Falha: sugestão OCR da frente continuava visível no verso. Reload automático do harness expirou; não contado.
- R17: 20/20 verificações concluídas, mesma falha de reload automático do harness (inclusive espera DOMContentLoaded, não homologado). Sugestão OCR agora identificada por folha/face/hash, apagada ao trocar origem; troca durante consulta impede POST antigo (0 novos requests). Guard descarta respostas atrasadas; caminho após POST não testado separadamente.
- Tesseract por real HTTP200 em frente/verso, três palavras de fixture impressa em cada. Nenhum campo alterado. HTR real de vocabulário fechado (receita R11), duas correções sintéticas explícitas e linha inédita: ação, pão, [?] (janela desconhecida). Sem treino em livro real, sem modelo neural de HTR.
- Versões fiel, revisão ortográfica e tradução/anotação são campos manuais distintos e preservados em cada face. Cancelamento de cópia para revisão respeitado. Glifo [?] explícito, sem treino, com hash/rect/face; original vinculado não pode ser sobrescrito.
- Reabertura explícita: **9/9** em servidor, porta e browser profile novos; backup sintético, reexport exatamente igual e SHA conferido; originais, seis campos textuais, perfil 2 linhas/4 palavras e recibo preservados. Isto não valida reload automático.
- R16 65/65 e R11 histórico não repetidos. Não acessar 1.780 quadros privados, não baixar modelos nem alegar leitura livre de manuscritos. Sem mudança estável.
- Somente livro3d.js alterado, SHA 87d9a35508f781df9ad68b684a8f87364e74df1b91bb207d7aabc27b4a223e89, todos demais 10 componentes pinados. Recibo SHA 0a7b51c73c8a0ad34ee93012ad11b4b580f3385b327126b32c4373f6ad276dfb.

## Reproduzir em cópia descartável (não no checkout estável)
Parent exato R16: b28c681a8f174467cae8ebdbfa53f69d49f774c5, todas as 11 fontes abaixo confirmadas por blob no mesmo commit. Este novo diretório é overlay candidato; não substitui R15/R16 ou o pacote instalado. Monte em uma pasta scratch `source/` com estes arquivos e aplique somente `overlay/livro3d.js`; copie `source-pins.json` e os dois scripts para a raiz scratch. `ESCRIBA_CANDIDATE_JS=87d9a35508f781df9ad68b684a8f87364e74df1b91bb207d7aabc27b4a223e89` no ambiente. Python, Pillow, Playwright, psutil, Edge headless, fontes instaladas R11 e Tesseract por previamente disponíveis; não instalar automaticamente. Rode `python qa-text.py`, captura baseline/candidate de OCR/HTR e gera livro exclusivamente sintético. O timeout reload ficou declarado; `python qa-restore-new.py` em seguida usa somente esse backup sintético para demonstrar reabertura explícita em perfil novo. Não reutilizar o diretório de prova.

- `experimentos/escriba-livro3d-r13/review-core.js` → `review-core.js`, blob `a0fb315cabefbe59b20421c00ffc42db16fa506e`
- `experimentos/escriba-livro3d-r13/review-ui.js` → `review-ui.js`, blob `638d23abebc85a0f653cc16ed43760af655079db`
- `experimentos/escriba-livro3d-r16/candidate/livro3d.css` → `livro3d.css`, blob `173bcee05d55dd26ab1dd998fb35aa06c118da1e`
- `experimentos/escriba-livro3d-r12/htr-ui.js` → `htr-ui.js`, blob `6a185fec6d9e606f3a8b721d6e19f3894d162135`
- `experimentos/escriba-livro3d-r12/livro3d-layout.js` → `livro3d-layout.js`, blob `81c51ca66badebb15d7bdbd663b960dabbed572b`
- `experimentos/escriba-livro3d-r11/htr-core.js` → `htr-core.js`, blob `6cacb4658f64df31e11353a51f1dcd275061ffb5`
- `experimentos/escriba-livro3d-r15/flap-geometry.js` → `flap-geometry.js`, blob `b0a33ec9c8ab119a6c012c22790ba4613a1150d7`
- `experimentos/escriba-livro3d-r15/flap-thickness.js` → `flap-thickness.js`, blob `289fef0ab335ac9ade0538dc52c3e1dcc3352fae`
- `experimentos/escriba-livro3d-r15/livro3d.js` → `livro3d.js`, blob `0a953a0a9c4d21c3afb196e7157716cadb1eaabb`
- `experimentos/escriba-livro3d-r16/candidate/livro3d.html` → `livro3d.html`, blob `f45dd4ea79328b5e327fbf0cf1c8784729a3bcc6`
- `experimentos/escriba-livro3d-r15/livro3d_local.py` → `livro3d_local.py`, blob `fbb11f8798ef560dfe0c3bc559c54b1de369102b`

Nenhum backup, dado ou quadro pessoal, imagem, fonte ou mídia publicada. Sem CI, instalação ou promoção.
