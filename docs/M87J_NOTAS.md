# M8.7j — Consenso de traços entre fotografias

Ferramenta local: Zoom isolado → Comparar várias fotos / consenso de traços. Selecionar até oito fotografias complementares da mesma região. A região original deve ter pelo menos 20 pixels por lado e no máximo 0,5 MP.

- SHA-256 de arquivo e dos pixels decodificados evita votos por duplicatas exatas. Não detecta toda recodificação com perda ou pequenas edições.
- Alinhamento SIFT/homografia, projeção em coordenadas nativas da foto de referência, cobertura mínima de 60%, amostragem mínima de 20 pixels e concordância local simétrica de tinta (limiar heurístico 0,45).
- Cada imagem aceita emite um voto por pixel coberto; três tratamentos derivados da mesma imagem não contam como fotos diferentes. Tinta estável candidata exige ao menos dois votos positivos e pelo menos dois terços dos votos disponíveis.
- Máscaras de consenso, divergência e observação isolada, contagens de cobertura e votos. As discordâncias podem sobrepor o consenso. Não funde com o alfabeto; não elimina tinta original e não faz super-resolução.
- No zoom da página importada, salva JSON e PNG em pasta local de consensos, sem substituir recortes. As fotos adicionais devem ser guardadas pelo usuário ou anexadas separadamente pela ferramenta de fotografias da página.
- A interface processa sincronicamente; pode ficar ocupada em seleções grandes. Uma foto ilegível pode interromper a operação. Limiares não calibrados para escrita real.
- Linhas do papel, sombras e ruído coincidentes também podem receber votos. Homografia não resolve toda curvatura do papel. Votos são geométricos, nunca evidência semântica independente.

Validação: 1.000 matrizes aleatórias contra referência escalar, integração com deslocamento e duplicatas de arquivo/pixels, regressões de recaptura (1.000), zoom (1.000) e fotografias. Botão acionado em Tkinter sob Xvfb Linux. Teste real separado: duas regiões com fotografias complementares aceitas, controles de duplicata e página diferente rejeitados, região com foto única não gera consenso. Não há tradução ou pronúncia nova confirmada; nenhuma foto privada incluída no pacote. Windows não homologado e regressão integral não executada.
