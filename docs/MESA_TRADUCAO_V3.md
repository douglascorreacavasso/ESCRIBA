# Mesa de Tradução V3 — investigação comparativa

- Escanear seleção agora acrescenta hipóteses de agrupamento em faixas horizontais largas, com três máscaras de origem separadas. Não altera a fotografia nem pressupõe quantidade de palavras, direção de leitura ou significado.
- O método aparece na lista de candidatos. Revisões anteriores continuam válidas por identificador; repetir a varredura não duplica a mesma proposta.
- A varredura de página inteira continua sendo a anterior. A melhoria é guiada, não identificação independente de língua.
- Auditoria privada: 28 faces estimadas, 3457 candidatos e 2240 alvos examinados na rodada cega da V2. Nenhuma tradução. Na página 21, as caixas antigas têm 1/7 coincidências cegas, 2/7 após recorte V2 e 5/7 após recorte V3. As caixas mais justas anotadas pela IA alcançaram 7/7 após recorte V3. IoU >= 0,45; não é precisão linguística nem teste independente. O limiar e a faixa foram escolhidos exploratoriamente.
- Próxima etapa de decifração: formar inventário de unidades recorrentes com direção alternativa e evidência de correspondência independente, testar hipóteses de idioma usando referências reais. Não se declara traduzida uma palavra por associação temática.
- Testes: regressões da Mesa V1/V2 e fluxo de faixa sintético. Windows e regressão integral não homologados.
