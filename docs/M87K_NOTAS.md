# M8.7k — Biblioteca de exemplares gráficos revisados

No zoom de uma página importada: **Biblioteca de exemplares / revisar família**.
Em consenso válido: **Revisar consenso como exemplar**. Cadastre o rótulo da página
lógica (o mesmo para todas as fotos da página), a família gráfica e a decisão
incerto, semelhante ou diferente. O estado padrão é incerto.

- SQLite por livro: exemplares_graficos.sqlite. Identidade por SHA-256 da fotografia,
  caixa normalizada, tipo e SHA-256 da máscara. Conserva perfil de 64×64, metadados
  de procedência e histórico append-only de revisões; não altera o alfabeto anterior.
- Consulta de exemplares revisados: limiar Chamfer 1,25, filtro topológico e
  proporcional do comparador anterior. Variações de até ±8 graus. São heurísticas
  não calibradas; distância não é probabilidade. As consultas abaixo de 40 pixels
  nativos são rejeitadas. Limite de 0,5 MP e 5.000 exemplares.
- Um voto adicional por página lógica; exclui mesma origem, mesma página,
  máscaras idênticas e repetições por página. Rótulos de página são manuais.
- Negativos próximos sinalizam contradição; famílias próximas sinalizam ambiguidade.
  Reclassificação de uma revisão como incerta a retira da consulta sem apagar histórico.
- Consenso continua sendo candidato: requer duas observações aceitas e procedência
  compatível. Não conta como várias páginas nem transfere significado ou pronúncia.
- O motor não agrupa sozinho as regiões, não integra automaticamente com o
  dicionário nem generaliza semanticamente. A busca é síncrona e linear sobre
  revisões; não foi testada em 5.000 exemplares.

## Validação
1.000 invariâncias sintéticas de translação; teste integrado de SQLite, negativos,
ambiguidades, duplicidade e consenso; 1.000 controles de consenso anteriores e
1.000 controles de zoom anteriores. Teste de abertura e cadastro/consulta da
nova janela por Tkinter/Xvfb Linux. Teste real privado: sete inscrições de página
21 armazenadas como incertas, 21 comparações integrais, nenhum par abaixo de
ou igual a 1,25 com compatibilidade topológica; controle de identidade com
distância zero e zero páginas adicionais. Consenso real de região ampla da
página 12 (duas observações, 29.435 pixels estáveis) cadastrado como incerto,
nenhum resultado promovido. O banco experimental e as fotos não são distribuídos.
Nenhum significado ou pronúncia real confirmado. Windows e regressão integral
pendentes. A ferramenta depende da revisão gráfica pelo usuário e da numeração
correta das páginas; não valida de forma independente se a página é a mesma.
