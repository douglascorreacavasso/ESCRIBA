# ESCRIBA R16 — diagnóstico de montagem, fluxo e foco (candidato)

R15 passou 21/21 verificações funcionais no navegador real isolado. Sua auditoria visual foi **retida**: aos 1366×768, os estados ativos de espessura virtual cortavam a última linha do diagnóstico. Aos 1920×1080 a mensagem estava completa. Preservamos o resultado e o primeiro erro de automação CSP no recibo sanitizado R15; não foram alteradas proteções.

## Alteração restrita

A origem é o CSS R13 (blob c645ad39f...) com limite de 46px no `#geometry`, rolagem interna sem foco e centro compacto com overflow oculto. Removemos esse teto por uma regra final de altura natural, quebra de texto e fallback de rolagem do painel central nos desktops limitados, sem ocultar nenhum eixo. O diagnóstico passa a ser região nomeada e focalizável via Tab, com foco visível. A regra de 11px e altura original do palco não são alteradas. Não se modifica JavaScript, pose, espessura virtual, dados, HTR, revisão, segurança, carregamento ou persistência.

## Evidência e pendência

12/12 contratos estáticos (diferença byte-a-byte reversível dos dois únicos arquivos CSS/HTML, 11 blobs de origem e os demais arquivos de app inalterados), prova SHA256 2790a8d61e2afd72416f60c6eb26612f554a736c2c5148512e29e039e95717d4. Pré-registro SHA256 fa5517d65aaf485fd06d614cbc285eea37532118093ea52ebe9d11e49211f503. Não é comprovação de render ou acessibilidade efetiva no navegador. Gate visual futuro real: 1366×768 e 1920×1080, OFF/3px/2px/limpeza; texto completo, sem overflow interno, sem sobreposição, palco utilizável, foco e rolagem acessíveis. R15 visual HOLD permanece até essa prova.

## Montagem da cópia isolada

Monte o app R15 nativo conforme suas instruções, com os 11 blobs em original-pins.json, usando os caminhos das rodadas R11/R12/R13/R15 nos commits ali registrados. Copie-os para original/ e candidate/; sobreponha somente os dois arquivos candidate/livro3d.css e candidate/livro3d.html desta rodada. Execute `python -B test-r16-source.py` em nova pasta QA, sem prova existente. Não é necessário reexecutar para consultar a prova. Nenhum teste anterior foi repetido, nenhum livro ou imagem real lido, nenhum instalador construído e nenhuma mudança na main ou instalação.
