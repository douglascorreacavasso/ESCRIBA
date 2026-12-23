# ESCRIBA R12 – Livro digital 3D, interface compacta

Candidato isolado; não instala, não substitui main nem perfil existente. Base R11 commit 6c84c9397e92a92af7ae2653ee34b66378a6a9a8. Substitua livro3d.html, livro3d.css, livro3d_local.py, htr-ui.js na cópia R11; acrescente livro3d-layout.js e aplique integracao-r11-r12.patch. Nenhum algoritmo HTR foi modificado. Use o mesmo comando do R11, outro perfil SQLite e outra porta.

## Uso
Acervo e Abas no painel esquerdo; Leitura, Aprender (Palavras/Glifos), Backup no direito. O palco do livro permanece visível com rolagem independente dos painéis. Original ampliável em diálogo com zoom e Esc; foco retorna ao botão. Setas, Home e End percorrem abas. A preferência visual permanece na sessão, e o backup mantém textos e imagens intactos. Ao carregar novo recorte, rótulo anterior é apagado; confirmação lista as caixas numeradas com rótulos antes de gravar. Verifique a correspondência visual: o programa não pode assegurar que a legenda dada pelo operador esteja correta.

## Provas e limites
Comparação A/B no servidor real pin e57ac5c, navegador Edge isolado, páginas e desenhos fabricados para o teste. R11 documento 1996 px, ao chegar ao HTR o palco fica fora da tela em ambas resoluções. R12 1366×768 e 1920×1080: documento encaixado sem rolagem global, palco integral visível (345 e 464 px), textos separados, diálogo de original, abas multidirecionais, teclado e persistência. R10: 27/27 UI, OCR português nativo de 4 palavras impressas; R11: 11/11 fluxo de aprendizagem com vocabulário fechado; R12: resultados e medidas em prova-r12-layout.json. Terceira fonte Segoe Print, ausente do treino, três palavras abstidas; não comprova generalização. OCR não substitui transcrição fiel; HTR livre de autor real não aprovado. Sem simulação física completa de abas. Sem livros reais, sem dados privados ou fonte redistribuída. Capturas A/B locais com páginas sintéticas; não há publicação das imagens.

## Reproduzir
Python, Pillow, Playwright, Edge, fontes locais Segoe Script, Segoe Print e Freehand521 BT; Tesseract português para OCR. Defina ESCRIBA_R9_PIN como checkout pin e57ac5c, ESCRIBA_R11 como caminho da cópia R11. Execute python -B prove_layout_r12.py, prove_livro3d.py, prove_livro3d_native.py e prove_htr_r11.py. Provas não instalam nem iniciam navegador visível.
