## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-11T05:25:39Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/contract-design/contract-summary.md > blocos shared-schema de U4 (SimilarityResult.dataset) e de U1 (RunContext) | Tipos que atravessam fronteiras são usados sem definição: `DatasetRef` (campo `SimilarityResult.dataset`), `ProvenanceEntry` e `DependencyStatus` (métodos de `RunContext`). Os campos de `ExecutionSummary` aparecem só em prosa no C10, e `RunRecord` (citado em `components.md`) não aparece. Um desenvolvedor de U4 ou de U1 teria de adivinhar a forma desses valores. | Definir nos blocos shared-schema do Unit dono (U1 para `ProvenanceEntry`, `DependencyStatus` e `ExecutionSummary`; U4 para `DatasetRef`) os atributos de cada tipo, ou trocá-los por tipos já definidos. Dizer se `RunRecord` é o mesmo que `RunContext` ou outro tipo. | New |
| R-02 | Major | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/contract-design/contract-summary.md > bloco de U4, boundaries C6 e Contrato C6; confrontar com components.md > PipelineCli behaviour | O C6 diz que o `OutputWriter` define o código de saída de execução parcial. Em `components.md` quem define o código de saída é o `PipelineCli`, e o C9 tem U1 (estendido por U5) como dono da CLI. Há dois donos para a mesma decisão. O contrato também não diz qual categoria de saída se aplica quando `DetectionResult.status` é `no_islands_detected` ou `threshold_unreliable` no pipeline completo (presume-se sucesso, mas não está escrito). | Atribuir o código de saída ao `PipelineCli` no C6 e no C9. Escrever, na tabela de categorias do C9, a categoria usada para ausência de ilhas, limiar não confiável e similaridade `not_applicable`. Os números continuam em Functional Design. | New |
| R-03 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/contract-design/contract-summary.md > shared-schema de U2 (completeness_status) e Contrato C3 | `LandCoverLayer.completeness_status` admite `incomplete`, mas as invariantes e o C3 dizem que uma camada incompleta nunca é produzida (U2 lança exceção). O valor `incomplete` fica inalcançável e o consumidor não sabe se deve tratá-lo. | Restringir o campo a `complete` ou declarar que `incomplete` só aparece em informação de diagnóstico. Manter o atributo, que `components.md` lista. | New |
| R-04 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/contract-design/contract-summary.md > shared-schema de U4 (IslandEmbedding, SimilarMatch, SimilarityResult) e de U2 (TileRecord) | `IslandEmbedding` ganhou `island_id` e `SimilarMatch` ganhou `embedding_id`, que em `components.md` são referências entre entidades e não atributos. `SimilarityResult`, `DetectionResult`, `TileRecord` e `CompatibilityCheck` não existem como entidades em `components.md`. Os valores `clay_model` e `geo_foundation_models` de `failed_dependency` se sobrepõem. | Registrar que esses tipos são wrappers de fronteira e que os dois campos de referência são chaves estrangeiras das entidades aprovadas. Definir quando se usa cada um dos valores sobrepostos de `failed_dependency`. | New |
| R-05 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/contract-design/contract-summary.md > shared-schema de U1 (SceneSelection.asset_hrefs) e C8 (secrets) | A regra de mascaramento cobre valores do `.env`, mas `asset_hrefs` pode conter URLs assinadas ou com token na query. Elas passam por `ToolPort.call`, por logs e pela procedência, e podem chegar a exceções ou relatório. | Acrescentar à regra de segredos que URLs de ativos têm a query removida ou mascarada em log, exceção, relatório e metadados dos arquivos de saída. | New |
| R-06 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/contract-design/contract-summary.md > Contrato C2 (Falha) e C10 (GeoJSON) | O C2 só diz que o corte terminou com falha quando `statistics_available` é falso. Não diz o que o pipeline completo faz com `status='threshold_unreliable'` quando a causa é ausência de pixel válido (e não apenas menos de 30 células). O C10 não menciona a orientação dos anéis dos polígonos GeoJSON (regra da mão direita da RFC 7946). | Distinguir no C2 a ausência de pixel válido de limiar não confiável por poucas células. Citar no C10 a orientação dos anéis, como regra a validar nos testes de contrato. | New |
| R-07 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/contract-design/contract-summary.md > Rastreabilidade, parágrafo sobre as propriedades de Hypothesis | A propriedade do NDVI é ligada ao C2, mas o NDVI é interno ao U1 e não cruza a fronteira C2, que leva `LstRaster` a U3. | Ligar a propriedade do NDVI ao Unit U1 e manter o C2 como apoio apenas da propriedade de H3. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| Leitura manual do grafo de dependências | C1 a C8 seguem arestas declaradas, incluindo U5 para U2 direto. Nenhum consumidor importa de Unit posterior e não há ciclo. | Consistente. |
| Conferência dos nomes de ferramentas MCP do C11 | `stac_search_multi`, `list_collections`, `read_window`, `vector_features`, `embed_tile`, `search_embeddings`, `index_cell` e `lookup_embeddings` existem nos servidores instalados. | Consistente. O C11 não afirma Clay v1.5 nem base global disponíveis e os registra em Open questions. |
| Conferência de Q1 a Q4 | Posse pelo provedor, três estados de similaridade, quatro categorias de saída sem números e ausência de `schema_version` estão refletidos. | Consistente. |
| Conferência da rastreabilidade | FR, US e ADR citados existem em `requirements.md` e `stories.md`. | Sem erro encontrado. |

### Summary

Os onze contratos seguem o grafo de Units, honram o ADR-010, as respostas Q1 a Q4 e a RFC 7946, e usam nomes reais de ferramentas MCP sem afirmar disponibilidade do Clay v1.5. Antes de aprovar, vale resolver dois pontos: os tipos de fronteira sem definição e o dono do código de saída parcial.
