# ESCRIBA: aprende a ordenar revisões, não a traduzir

O grafo investigativo é a fonte da fila nativa. O candidato conta
revisões explícitas por tipo de tarefa em outros manuscritos,
aplica suavização Beta(2,2) e faz um ajuste limitado. A ordem das
tarefas urgentes (prioridade ≥95) não muda. Sem ao menos duas
origens e quatro revisões de um tipo, não ajusta sua prioridade.
Rejeições permanecem rejeitadas. O motor não lê conteúdo oculto,
não conclui semântica, direção ou pronúncia e não grava sugestões
como novas evidências.

## API Python opt-in

Use `registrar(grafo_validado, id_manuscrito, {id_da_tarefa: True|False})`
para obter os registros mínimos de utilidade de uma revisão humana.
Use o mesmo identificador SHA-256 estável para todas as fotos de um
mesmo manuscrito. O histórico contém apenas IDs, tipo e sinal booleano.
Guarde-o separadamente, sujeito a revisão; ele não reescreve o léxico.
Ao analisar outro manuscrito, chame:

```python
from escriba.grafo_investigativo import reconstruir
r = reconstruir(pasta, id_lexico, alinhamento,
                revisao_lab={"manuscrito": id_manuscrito, "revisoes": historico})
print(r["fila_lab"]["sugestoes"])
```

O uso normal sem `revisao_lab` permanece idêntico. A rota interna
preserva `fila`, hipóteses, arestas, resumo e arquivos. A opção não altera
a tela nem o instalador.

## Provas

Quatro manuscritos sintéticos, 32 pareceres controlados e cinco manuscritos
sintéticos separados. No recorte em que cadastrar controles era o primeiro
passo útil entre tarefas não urgentes: fila nativa 0/5, modelo 5/5, heurística
determinística de priorizar controles 5/5. Não superou a regra simples.
As tarefas urgentes permaneceram no topo; o teste nativo de grafo passou
1000/1000 casos. Sem manuscritos ou imagens privadas, e sem evidência
de ganho em manuscritos reais.

No ambiente com NumPy e OpenCV, da pasta `PROGRAMA`:
```
PYTHONPATH=. python testes/teste_aprender_revisao.py
PYTHONPATH=. python testes/teste_grafo_investigativo.py
```
