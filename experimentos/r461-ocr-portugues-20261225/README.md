# ESCRIBA — candidata R461 OCR português (pré-treinado externo)

**Não promovida. Escopo exclusivo:** prova objetiva de reconhecimento OCR de texto **impresso sintético**, local, em português. Não valida manuscritos livres, HTR, glifos, símbolos, interpretações, traduções, o scanner R28, a edição 3D ou qualquer livro verdadeiro. Não modifica a instalação, máquina de aprendizado anterior, acervo, histórico, scanner, configuração global ou dados.

## Fonte e motor real
- ESCRIBA `PROGRAMA/escriba/ocr_local.py` e dependências próprias em `e57ac5c832484fcd525727295f254e1e4ae7a127`. `reconhecer(path,'por',psm)` executa Tesseract e devolve texto **OCR não revisado**, palavras, confiança, caixas e linhas. `executar(... --oem 1 ...)` confirma explicitamente LSTM no mesmo arquivo sintético. Tesseract 5.5.0.20241111, pacote por.traineddata 15.336.931 bytes, SHA256 `016c6a371bb1e4c48fe521908cf3ba3d751fade0ab846ad5d4086b563f5c528c`; LSTM componente 842.924 bytes. O motor e pesos são pré-treinados de terceiros, **não rede neural própria do ESCRIBA**.
- Contrato portátil da Base `c3be6adefb425d887b31b18280c29683b2a52a52`, PLAYER R461. As quatro fábricas e sete arquivos fontes exatos foram validados por SHA256 e Git blob; nenhuma regra/peso de jogo.
- Preflight nativo: metacognição, regra de quatro valores (desconhecido não vira falso), fórmula largura×altura/confirmação, grafo de receita. Vínculo durável antes do trabalho nativo. Final usa conformidade da sequência real, regra e meta assert/reflect antes de evidência.
- Grafo próprio da bancada OCR: 13 nós semânticos tipados, pulsos de pin/linguagem/OCR/LSTM/layout/confiança, caminhos por modo, menor caminho Dijkstra com certificado de desigualdades de Bellman e reconstrução canônica. Reutilização versionada exige certificado íntegro; execução repetida é nova inferência, reabertura do ID retoma somente auditoria. Coordenadas 3D por SVD com 10 provas de treino exatas do oráculo; apenas ranqueamento, **não treinamento dos pesos OCR**. Não toca no grafo privado de manuscritos.
- Fixture sintética própria contém fontes Arial/Calibri/Times e frases separadas por famílias. Oráculo independente usa verdade pré-registrada, distância de edição CER, composição de linhas, caixas, e Bellman-Ford. Evidência positiva de execução OCR **não equivale à aprovação de uma transcrição real**. A configuração da bancada deve permanecer limitada ao diretório de fixtures sintéticas autorizado; o marcador local synthetic não autentica a proveniência externa. Não há integração pública nem carregamento arbitrário de arquivos.

## Resultado delimitado (Windows)
| Critério | Resultado |
|---|---|
| Casos pré-registrados | 40/40: treino 10, dev 6, holdout 14, negativos 10 |
| Holdouts OCR texto verdadeiro | 14/14 exatos (CER=0), nativas + OEM1 |
| Repetição warm, mesma operação nativa nova | 14/14 |
| Restart/idempotência, ID conflitante, split, corrupção de rota e preflight | 7/7 |
| Negativos inseridos no grafo positivo; dev/holdout em aprendizado 3D | 0; 0 |
| P50 cold → warm | 1.320,74 → 830,20 ms (-37,1%) |
| P95 cold → warm | 1.522,89 → 978,04 ms (-35,8%) |
| Regressão OCR própria | teste original bloqueado por falta de DejaVuSans.ttf; a mesma lógica executada sem editar original e substituindo exclusivamente fonte da fixture por Arial passou (OCR real HELLO WORLD 123 + registro/tradução identidade). Não alegamos suíte original integral/GUI. |
| Pesos e fonte OCR original | hashes iguais; nenhuma promoção |

O ganho de tempo é medido dentro da mesma candidata em n=14, não comprova inteligência geral ou aumento de qualidade de OCR sobre baseline. Não há ajuste após holdout. Não se mistura com análise de manuscritos.

## Avaliação lado a lado
Requer Python/Pillow/numpy/OpenCV, Tesseract e por.traineddata exatos já instalados, fontes Windows indicadas, fontes do ESCRIBA e checkouts das quatro fábricas. Nenhum download ou instalação automática. Reconstituir o candidato com:
```
python prepare_local.py --escriba-programa <PROGRAMA-do-repo> --factory-repos-root <repos-locais> --output <pasta-nova>
cd <pasta-nova>
python -B benchmark.py
python -B demo.py
```
O launcher `LAUNCH-ESCRIBA-OCR-QA.cmd` executa somente a demonstração sintética local. Pesos, executáveis de terceiros e dados privados não são redistribuídos. Documentação Base tem registro separado. Integração à interface instalada e HTR/segmentação do scanner permanecem pendentes de suas próprias homologações.

