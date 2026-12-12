## Review

**Verdict:** READY
**Reviewer:** aidlc-product-lead-agent
**Date:** 2026-12-11T04:14:43Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/requirements-analysis/requirements.md > FR8.4 and Out of scope | A resposta Q8 pede que o relatório-resumo contenha "Mitigation suggestions". FR8.4 omite esse item e "Recomendações de mitigação de calor urbano" aparece em Out of scope. Isso contradiz o que a pessoa respondeu, sem registro de decisão dela. | Incluir as sugestões de mitigação em FR8.4 com um critério verificável (por exemplo, ao menos uma sugestão por ilha de calor, ligada à cobertura do solo dominante), ou perguntar à pessoa se quer excluí-las e registrar a resposta. Remover o item de Out of scope se for mantido. | Resolved (reviewer) |
| R-02 | Major | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/requirements-analysis/requirements.md > FR2.3 and FR2.4 | A regra de seleção da cena não tem critério de aprovação. FR2.4 diz "ampliar a busca para uma janela de 30 dias", mas não diz 30 dias contados a partir de quando, nem qual cena escolher dentro da janela (menor nuvem? mais recente?) nem o que acontece se todas as cenas da janela tiverem 20% ou mais de nuvens. FR2.3 não define "mais recente" em relação a que data de referência. | Definir a data de referência, a janela de 30 dias (início e fim), o critério de escolha dentro dela e o resultado quando nenhuma cena servir (cena aceita com aviso ou falha de FR2.7). | Resolved (reviewer) |
| R-03 | Major | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/requirements-analysis/requirements.md > FR5.4 and FR5.5 | "Espacialmente adjacentes" não define vizinhança (compartilhar aresta, ou k-ring). "Ordenar por área geográfica e intensidade térmica" não diz como combinar dois critérios, e FR7.1 depende dessa ordem para escolher as 5 maiores ilhas. Dois desenvolvedores obteriam listas diferentes. | Definir a adjacência (por exemplo, células H3 vizinhas de anel 1) e a regra de ordenação (critério primário e desempate, ou um índice único). Dizer se "5 maiores" de FR7.1 segue essa ordem. | Resolved (reviewer) |
| R-04 | Major | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/requirements-analysis/requirements.md > FR7.3, FR7.4 and Assumptions & Open Questions OQ2 | O requisito central de similaridade global depende de `geo-embedding-search` e de uma base de embeddings compatível com Clay v1.5. O próprio documento diz que o servidor não consta das ferramentas disponíveis. Não está definido o que conta como "melhor correspondência" (métrica de similaridade) nem o que a entrega mostra quando a base não existe. | Registrar a métrica de similaridade e o resultado esperado do relatório quando a busca estiver indisponível (limitação documentada, conforme FR7.7). Resolver OQ2 antes de aprovar, ou marcar FR7.3 e FR7.4 explicitamente como dependentes dessa confirmação. | Resolved (reviewer) |
| R-05 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/requirements-analysis/requirements.md > FR1.4, FR9.2, FR3.5 | Termos sem limiar: "mensagem clara" (FR1.4), "poucas células válidas" (FR9.2) e a lista de máscaras de nuvem e sombra (FR3.5, sem dizer qual banda de qualidade). | Dar um número mínimo de células válidas em FR9.2, citar a banda de qualidade usada em FR3.5 e dizer em FR1.4 o que a mensagem deve conter (campo e motivo). | Resolved (reviewer) |
| R-06 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/requirements-analysis/requirements.md > FR4.5 and FR9.5 | Falta a regra para a cobertura do solo dominante em caso de empate, de célula sem polígono OSM e de sobreposição entre uso do solo e edificações. | Definir o critério de dominância (maior área) e o rótulo para célula sem cobertura OSM. | Resolved (reviewer) |
| R-07 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/requirements-analysis/requirements.md > NFR1 and NFR5 | NFR1 exige saídas idênticas, mas a busca de embeddings externa pode não ser determinística. NFR5 (30 minutos) é suposição não pedida; está marcada como [assumption] e em OQ3, o que é correto, mas o limite precisa de confirmação antes de virar critério de teste. | Restringir NFR1 às etapas locais (ou dizer a tolerância para a busca) e confirmar ou remover o limite de NFR5 no portão. | Resolved (reviewer) |
| R-08 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/requirements-analysis/requirements.md > FR7.7, FR9.6 and FR8.5 | Quando Clay v1.5, a base global ou o MCP de busca estão indisponíveis, o texto diz "documentar e pedir aprovação" ou "parar ou pedir aprovação". Não diz se as saídas das etapas já concluídas (polígonos, mapa H3, PNG) são entregues, nem qual o código de saída da execução parcial. Uma CLI local pode ser executada sem interação. | Dizer se a execução entrega as saídas das etapas concluídas com o relatório indicando a limitação, e qual código de saída vale nesse caso. | New |
| R-09 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/requirements-analysis/requirements.md > FR9.2 and FR8.6 | No caso "menos de 30 células válidas ou desvio padrão zero" o relatório não deve trazer similaridade nem sugestões de mitigação, pois não há ilhas. Isso não está dito, só vale por inferência de FR8.6. | Dizer em FR9.2 que o relatório omite sugestões e busca de similaridade, com a indicação de que não se aplicam. | New |
| R-10 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/requirements-analysis/requirements.md > FR7.4 | Não há regra para uma base que devolve menos de 3 correspondências para uma ilha. | Dizer que o relatório lista as correspondências disponíveis e informa o número devolvido. | New |
| R-11 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/requirements-analysis/requirements.md > Análise da intenção, FR9.3, FR9.4 and FR2.8 | O texto afirma que nada foi acrescentado além do curso. Escrita atômica (FR9.3), timeouts com espera crescente (FR9.4) e a opção de data de referência na CLI (FR2.8) vêm da lista de casos de borda e não de Q1 a Q8. São acréscimos pequenos e de baixo risco. | Marcar essas linhas como derivadas da lista de casos de borda e não do curso, para a pessoa aceitar ou remover. | New |

> R-01 Reviewer note: FR8.4 agora exige sugestões de mitigação por ilha, ligadas à classe de cobertura e à participação em área, sem estimar redução de temperatura. A lista "Out of scope" só exclui a estimativa de redução, o que condiz com as linhas finais do Q8.

> R-02 Reviewer note: FR2.3 define a ordem de seleção e o desempate. FR2.8 define a data de referência e as janelas de 16 e 30 dias. FR2.7 define o erro quando nenhuma cena qualifica. FR2.9 cobre a área inteira por uma só cena.

> R-03 Reviewer note: FR5.4 define adjacência como distância 1 na grade H3. FR5.5 define o ranking (área, depois LST média, depois identificador). FR5.8 define o identificador estável. FR7.1 passa a depender de uma ordem determinística.

> R-04 Reviewer note: FR7.9 deixa a métrica a cargo da base e exige registrá-la. FR7.3, FR7.7 e OQ2 definem o comportamento sem base ou sem servidor: documentar a limitação e pedir aprovação. FR7.10 impede tratar `lookup_embeddings` como busca global sem verificação.

> R-05 Reviewer note: FR1.4 diz qual campo falhou e o motivo. FR9.2 fixa o mínimo de 30 células, marcado como suposição e levado a OQ3. FR3.5 nomeia QA_PIXEL.

> R-06 Reviewer note: FR4.5 define o desempate alfabético. FR4.7 trata a área sem polígono como `unclassified`. FR4.8 conta a sobreposição de edificação e uso do solo uma só vez, como `building`.

> R-07 Reviewer note: NFR1 limita a reprodutibilidade às etapas locais e registra a base, a versão e a data da consulta. NFR5 troca o limite de 30 minutos por registro de duração.

### Verificações adicionais

- **traceability.json**: os IDs conferem com requirements.md nas duas direções (FR1 com 4 itens, FR2 com 9, FR3 com 8, FR4 com 8, FR5 com 9, FR6 com 2, FR7 com 10, FR8 com 7, FR9 com 6, NFR1 a NFR8). Não há ID órfão nem ausente.
- **Tabela do curso**: REQ-1 a REQ-7 mapeiam para FR1 a FR8, e FR9 aparece como transversal. Todo FR e todo REQ tem cobertura.
- **Dados reais**: FR2.7 e FR9.6 proíbem dados simulados. FR7.7 e FR9.6 proíbem trocar o Clay v1.5 por outro modelo.
- **Sem ilha de calor**: FR9.1 mantém o mapa H3 e o PNG e esvazia somente a coleção de polígonos, com um `FeatureCollection` válido.

### Summary

Os sete achados anteriores foram resolvidos com regras determinísticas e testáveis. Restam quatro lacunas menores, que não impedem a implementação e que a pessoa pode pesar na aprovação.
