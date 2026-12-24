# ESCRIBA Livro 3D R15 – espessura virtual de abas (experimental)

Camada opcional e aditiva sobre o R14, commit 973eb603d05f9b0ad2a6de52f28994b24ebdbc7a. Em Montagem / Abas, a análise de sólidos virtuais começa **desativada**; marcar a caixa ativa a análise estática somente da face atual. Digitar espessuras virtuais da folha e aba entre 0,1 e 20 px não modifica o livro, suas imagens, anotações, geometria ou aprendizagem. Não há conversão para milímetros.

Modela sólidos retangulares rígidos centrados nas superfícies de espessura zero da pose R14, preservando posições e dobradiças locais. O teorema dos eixos separadores (até 15 eixos, tolerância 0,0001 px) diferencia separação, contato e sobreposição volumétrica. Eixos/dimensões inválidos produzem abstenção. A análise não resolve nem desloca a montagem, e não representa dobradiças reais, escalas, folgas, adesivos, papel flexível, forças, colisão ao longo do movimento ou entre páginas. Poses muito perto dos limites numéricos são classificadas como contato. As simulações não certificam a construção física.

## Provas novas e limites

- 240/240 pares sintéticos novos concordaram com oráculo independente de interseção de semiespaços por enumeração de vértices/ordem afim: 111 sobreposições volumétricas e 129 separações. Sem erros em troca dos painéis ou alteração dos dados. R14 ideal (não projetado para sólidos) identificou 105 dos 111 como cruzamento; AABB deu 27 alertas a mais. Contatos de face, aresta e canto e tolerância testados separadamente.
- Na hierarquia nativa, gap 2 px entre níveis em repouso: espessura 3 px alerta duas sobreposições; 2 px indica dois contatos; 1 px não alerta. A pose R14 permanece idêntica.
- 37/37 verificações geométricas/contratos, 0,06496 s; 8/8 verificações da nova rota local real, CSP preservada e servidor encerrado. Integração de handler avaliada com VM/controles simulados; **nenhuma homologação browser/GUI**.
- Nenhuma leitura ou alteração de livros, desenhos, OCR/HTR, banco, instalação ou revisão. Não se reexecutou a bateria R14.
- Pré-registro congelado localmente antes de qualquer caso. O lock inicial é preservado; o lock final corrige apenas a comparação de fonte para remover o ponto-e-vírgula inserido pelo novo hook antes da execução. Publicação do protocolo e resultado simultâneos, não alegação de registro remoto anterior.
- Provas SHA256: geometria 0d2ffa65e456cee85f8deab6fc1f561a2b77f57f47df4b9d7c33f26796de8896, rota 96c6a98784df0ef298f3fe979d94c669cd34945365a39a9e4f0c06ae6a5fc54e, lock 211a0b725f713879e829e7aa70e778214201f7f080a9a632ef0fd65fed47be54.

## Candidato e reprodução independente

Parta da cópia R14 conforme as instruções da rodada anterior. Preserve os componentes CSS/HTR/revisão/layout; sobreponha somente `livro3d.html`, `livro3d.js`, `livro3d_local.py` e adicione `flap-thickness.js`. `flap-geometry.js` é byte-idêntico a R14. Os quatro arquivos originais são snapshots exatos para prova; não são servidos. Os testes são `node test-r15.cjs` e `python -B test-r15-route.py` a partir de uma cópia de QA nova (provas não sobrescritas). Não é necessário reexecutar para consultar os resultados. Não foi construído instalador. Esta branch experimental não altera main.
