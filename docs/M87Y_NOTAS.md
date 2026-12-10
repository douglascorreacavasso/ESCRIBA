# M8.7y — Raízes e modificadores candidatos

Em Investigação → Recorrências entre páginas → Raízes e modificadores, selecione 1–64 regiões. O motor usa componentes conectados de três máscaras alinhadas, correspondência mútua por IoU ≥0,5 e relações espaciais de marca superior/inferior que persistem nos três tratamentos. Não considera tratamentos da mesma foto evidências independentes. Até 128 componentes por máscara; o truncamento é explicitado. Não separa letras conectadas nem recupera ordem de escrita.

Referências visuais locais (até 500) previamente cadastradas são comparadas por componente, em cada tratamento. A fonte e o modo de leitura são preservados; valores não são atribuídos à inscrição. Nenhum glifo externo novo ou fonte tipográfica acompanha o pacote. As referências sintéticas testam apenas o mecanismo, não a autenticidade de um alfabeto.

Ensaio privado: 17 regiões (10 regiões anteriores e sete sementes), 79 componentes estáveis, quatro relações posicionais (páginas 7, 20 e 23), nenhuma nas sementes. Nove máscaras truncadas. Nenhuma referência externa cadastrada usada. Zero traduções e pronúncias confirmadas. Não houve regressão integral, homologação Windows nem teste de teto rígido de RAM. O novo motor não está integrado à fila autônoma.

Testes: 100 casos de marca estável e 100 com ausência em um tratamento; duas referências sintéticas com modos distintos; regressão de referências e 1.000 casos de perfil fonético; interface Linux com seleção única, execução e gravação.
