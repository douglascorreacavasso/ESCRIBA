# ESCRIBA R13 — Revisão autoral de glifo ligado ao original

Candidato isolado, base R12 78e41bf41808110a84c2c9b729dec479028fe8cd e R11 6c84c9397e92a92af7ae2653ee34b66378a6a9a8. Não instala nem substitui a versão principal ou o perfil do usuário.

## Fluxo novo
Em Aprender → Glifos → Revisão de glifos com origem, selecione a página, frente/verso ou face da aba digitalizada. Informe o retângulo em pixels, prepare o recorte e compare visualmente com o original. O programa registra a referência da face, SHA do original, dimensões, retângulo, hash de pixels do recorte e a decisão humana. Não salva uma segunda cópia dos pixels no recibo.

- Confirmar sugestão: exige sugestão disponível e confirmação visual.
- Corrigir e ensinar: uma letra fiel, inclusive acento; não altera transcrição nem revisão. A calibração registra somente um exemplo por recorte confirmado.
- Manter [?]: registra desconhecido, sem treino ou texto inventado. Pode ser corrigido depois, sem apagar o evento anterior.
- Recibos persistem ao salvar, reabrir, exportar e restaurar; origem e decisões verificadas. Backups anteriores ganham diário vazio.
- A troca/remoção de uma face já anotada é bloqueada nesta versão para preservar evidência. Crie uma nova folha/aba para outra versão; edição versionada da mesma face é pendente.

A leitura de palavras cursivas segue experimental e com abstenção. Os rótulos de teste são autorais e sintéticos; não demonstram reconhecimento da caligrafia de Douglas nem de livros reais. O modelo pode sugerir algo errado. Não automatize a transcrição fiel ou a correção ortográfica sem revisão humana.

## Reproduzir
1. Mescle uma cópia dos sete arquivos R11/R12 identificados no README R12 (livro3d.js e htr-core.js da R11; HTML, CSS, servidor local, htr-ui e layout da R12) em base/ e copie para out/.
2. Sobreponha os seis arquivos deste candidato em out/ (review-core.js, review-ui.js, livro3d.js, livro3d.html, livro3d.css, livro3d_local.py). O servidor dedicado só serve em loopback e mantém CSP. Se integrar ao servidor R9 isolado, aplique o patch adicional de allowlist em revisao_r9.py. Não execute o servidor instalado.
3. Com Python, Pillow e Playwright já instalados, Edge local e arquivos prove_r13.py e prove_backup_r13.py ao lado de base/ e out/, execute:

       python -B prove_r13.py
       python -B prove_backup_r13.py

As provas usam desenhos sintéticos distintos gerados pelos próprios scripts, navegador oculto e contextos novos. Não exigem dados do usuário. Não redistribuir as imagens geradas ou backups. Para uso humano isolado, python -B out/livro3d_local.py --port 8766, em porta livre e navegador apropriado local.

## Resultados reais
- 19/19 novos gates no navegador local (A/B da presença do diário, limites de recorte, confirmação, abstenção, deduplicação, calibração, preservação SHA e textos, face verso/aba, reabertura, legado, adulteração da origem). Primeira tentativa de automação esbarrou em CSP; o teste foi corrigido sem alterar proteção. Segunda rodada detectou que o seletor mantinha o arquivo após recusa da troca de original; corrigi e validei em outra face.
- 4/4 nova prova de exportação/restauração, em contextos distintos, SHA e origem preservados.
- 6/6 verificações de registro real via IPC do RIP em perfil isolado, carta única external-verified e três cartas anteriores preservadas. O controlador finito específico L7-02 recusou esta tarefa; execução foi externa assistida, não gerada pelo RIP. Não marque como projeto completo.
- A prova browser interceptou duas solicitações a um host de proteção do navegador (nome registrado no recibo); nenhuma requisição não local foi autorizada pela rota de QA. Isto não é garantia global de offline nem mudança de CSP/antivírus.

Os três recibos JSON são agregados, sem dados de livros, imagens, chaves ou conteúdo privado. As duas capturas A/B foram inspecionadas localmente; não estão publicadas. O candidato não comprova OCR/HTR livre em manuscritos reais nem homologação física de abas.
