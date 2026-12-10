# Mesa de Tradução colaborativa — V1
Base acumulativa M8.7y (última entrega concluída). A M8.7z experimental interrompida não foi incorporada.

## Uso
- Abra **Imagem avulsa** na janela principal, sem criar livro. A cópia original é preservada em DADOS/mesas/avulsas/<hash>/. Para retomar, reabra a mesma imagem ou use Retomar mesa e escolha a cópia preservada.
- Se já houver livro e página selecionados, **Mesa de tradução** abre o original nativo da página e compartilha os exemplares com as outras faces desse livro.
- Escolha símbolo, texto, emblema, desenho ou indefinido. Em Marcar, arraste um oval ou retângulo. Identificar face aceita rótulos como folha 1 — frente e folha 1 — verso. Não pressupõe tamanho do corpus.
- Escanear página / Escanear seleção produz candidatos azuis. Compare com as marcações humanas em rosa. A associação por sobreposição é um-para-um, limiar IoU 0,45; não indica equivalência linguística. A varredura seleciona até 120 componentes e 40 grupos de texto por rodada, com falsos positivos e negativos possíveis.
- Selecione um candidato e aceite com a categoria escolhida, ou rejeite. O resultado automático é mantido. Em Corrigir traço, desenhe dentro de uma marca humana; o dourado é uma anotação e não altera o original. Ensinar forma ou Ensinar traço registra um exemplar revisado. Reclassificação, exclusão e alteração do traço invalidam seu exemplar anterior. Escaneie de novo para sugestões de categoria. A distância é heurística, não probabilidade.
- Nova hipótese exige tipo, proposta e evidência. Revisar hipótese guarda justificativa e estado. Investigar hipóteses semelhantes busca propostas de outras regiões da mesma foto por assinatura gráfica e permite registrar candidato com proveniência; não transfere confirmações.
- Língua / OCR registra uma língua candidata e abre OCR/tradução local para idiomas conhecidos, sobre seleção ou foto inteira. Requer Tesseract, idiomas e Argos instalados manualmente. Não identifica automaticamente línguas desconhecidas nem traduz escrita sem leitura estabelecida.

## Verificação e limites
Teste sintético de fluxo completo e 100 casos de pareamento; teste Tkinter em Linux de marcação, scanner, ensino e abertura OCR. O teste real da página 21 usa caixas anteriores como referência, não anotações independentes novas. O scanner não é um transcritor de escrita desconhecida. A aprendizagem atual é visual por exemplar, não treinamento de modelo linguístico. Não há integração automática com todos os motores anteriores; permanecem disponíveis. Sem homologação Windows, sem regressão integral, sem teste completo de tradução Argos. O scanner roda sincronicamente. Dados locais e nenhum material privado no pacote.
