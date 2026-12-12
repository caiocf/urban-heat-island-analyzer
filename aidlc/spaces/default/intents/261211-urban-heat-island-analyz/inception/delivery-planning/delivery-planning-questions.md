# Perguntas de Delivery Planning — Urban Heat Island Analyzer

Este estágio planeia a sequência de Bolts. Um Bolt é um passe de construção sobre uma parte do trabalho (um ou mais Units), que termina em algo que roda. Nada de código é escrito aqui, e nenhuma funcionalidade nova entra.

Fontes: `unit-of-work.md`, `unit-of-work-dependency.md` e `unit-of-work-story-map.md`, `contract-summary.md`, `requirements.md`, `stories.md`, `components.md`, `decisions.md` (ADR-001 a ADR-010) e as práticas da equipe (walking skeleton primeiro, test-after, 80% de cobertura de linhas em `src/`).

## O que o grafo de Units já decide

O grafo de Units é uma cadeia: U1, depois U2, U3, U4 e U5. U5 depende diretamente de U1, U2, U3 e U4.

A ordem entre Units é uma só, e a escolha econômica deste estágio se limita a como agrupar os Units em Bolts, onde ficam as validações técnicas e o que cada Bolt prova.

O walking skeleton (o primeiro corte que roda de ponta a ponta com dados reais, para provar que as peças se encaixam antes de construir o resto) já é o U1, e a prática da equipe o exige primeiro.

## Proposta de Bolts (um Bolt por Unit)

| Bolt | Unit | O que prova ao ser concluído | Validação técnica no início do Bolt |
|---|---|---|---|
| B1 | U1 `u1-skeleton-lst` | Dados reais do Landsat chegam até um PNG de temperatura e um resumo de execução sobre uma área de até 0,05 grau por 0,05 grau, sem simular nada | OQ1: acesso real aos pixels Landsat de nível 1 (ADR-008) |
| B2 | U2 `u2-land-cover` | Uso do solo e edificações reais do OpenStreetMap chegam em partes, sem perda silenciosa de dados | ADR-004: contagens por camada e estabilidade da fonte |
| B3 | U3 `u3-heat-islands` | A agregação H3 e as ilhas de calor saem determinísticas a partir da LST e do uso do solo reais | Nenhuma validação externa adicional |
| B4 | U4 `u4-similarity` | O Clay v1.5 gera embeddings e uma base global compatível devolve padrões semelhantes, ou a análise fica marcada como incompleta sem fabricar nada | OQ2: Clay v1.5, `geo-embedding-search` e base global compatível |
| B5 | U5 `u5-report-outputs` | O pipeline completo grava GeoJSON, mapa de calor H3, PNG e relatório com mitigação, e a execução parcial se comporta como no ADR-010 | Nenhuma validação externa adicional |

## Mapa proposto de dependências externas

| Dependência | Dono | Prazo ou risco | Bolt que bloqueia | Se atrasar |
|---|---|---|---|---|
| Credenciais USGS (e as de EarthData, se usadas) no `.env` | A pessoa | Depende do cadastro; o prazo não está no repositório | B1 | B1 e todos os seguintes ficam parados se não houver acesso aos dados reais; nada é simulado |
| Acesso aos pixels Landsat de nível 1 pela leitura direta ou por `geo-raster` | USGS | Sem credenciais a leitura de teste falhou | B1 | Decidir com a pessoa antes de mudar a fonte |
| API pública do OpenStreetMap (Overpass), usada por `geo-vector` | Serviço público | Falhou numa tentativa; limites de feições | B2 | Dividir mais as partes ou configurar a Overpass direta (ADR-004) |
| Clay v1.5 em `geo-foundation-models` | Servidor MCP instalado | Identificador do modelo não confirmado | B4 | B4 entrega a análise incompleta, sem fabricar (ADR-010) |
| `geo-embedding-search` e uma base global de embeddings compatível | Servidor MCP instalado e quem povoar a base | Nenhuma base global foi encontrada pronta | B4 | Análise incompleta; povoar a base seria mudança de escopo (ADR-007) |

---

## Q1. [Entrega] Qual o tamanho de um Bolt?

A. Um Bolt por Unit, cinco no total, como na proposta. Cada um tem uma validação técnica ou um objetivo próprio, então o resultado de cada Bolt é fácil de julgar.

B. Agrupar Units sem validação externa: U2 e U3 no mesmo Bolt, e os demais separados (quatro Bolts). Menos pontos de parada, mas o Bolt de U2 e U3 mistura a validação do OpenStreetMap com o algoritmo das ilhas.

C. Dois Bolts grossos: o walking skeleton (U1) e todo o resto. Poucas paradas, mas o segundo Bolt reúne os maiores riscos juntos.

X. Other (please specify)

[Answer]: A

Approve five Bolts, one per Unit.

- B1: Walking Skeleton and Land Surface Temperature.
- B2: OpenStreetMap and Land Cover.
- B3: H3 Aggregation and Heat Island Detection.
- B4: Geospatial Embeddings and Global Similarity.
- B5: Final Report, Heatmap and Complete CLI.

Preserve the walking skeleton as the first executable
delivery milestone.

Each Bolt must have explicit acceptance criteria,
automated tests and verification evidence.

Preserve the single modular Python application.

Do not introduce independently deployed services.

---

## Q2. [Entrega] Em qual momento as validações técnicas acontecem?

As validações de OQ1 (Landsat), ADR-004 (OpenStreetMap) e OQ2 (Clay v1.5 e base global) são pré-requisitos explícitos, e você pediu priorizá-las nas etapas de construção correspondentes.

A. No início do Bolt do Unit que depende de cada uma, como primeira tarefa e antes de declarar a etapa concluída. Nada de código além do Unit é adiantado.

B. Fazer a validação de OQ2 (a mais arriscada e a mais distante) como uma verificação curta, só de desenvolvimento, durante B1, para descobrir cedo se há Clay v1.5 e base global. Não constrói U4 antes da hora e mantém U4 em B4.

X. Other (please specify)

[Answer]: B

Preserve the technical validation at the beginning of
each corresponding Bolt.

Additionally, perform a short technical feasibility
check for OQ2 during B1.

Validate, where possible:

- Availability of the Clay v1.5 foundation model.
- The actual supported model identifier.
- Availability of geo-foundation-models.
- Availability of geo-embedding-search.
- Existence of a compatible global embedding database.
- Compatibility between generated embeddings and the
  embedding database.
- Authentication and configuration requirements.

This early verification is strictly a technical discovery
activity.

Do not implement U4 during B1.

Do not allow unavailable similarity dependencies to
block the walking skeleton.

Do not perform expensive model downloads, large data
transfers or paid cloud operations without approval.

Record the findings and preserve unresolved dependencies
as explicit technical risks.

Perform the complete OQ2 validation during B4.

Do not replace Clay v1.5 with another foundation model
without explicit approval.

Do not fabricate embeddings or similarity results.

---

## Q3. [Entrega] O mapa de dependências externas acima está certo?

Cada linha diz quem é o dono, o risco, qual Bolt bloqueia e o que fazer se atrasar. Um atraso nunca autoriza dados simulados nem outro modelo.

A. Está certo como proposto.

B. Precisa de ajuste (diga qual linha, o dono ou o prazo certo).

X. Other (please specify)

[Answer]: A

Approve the external dependency map with the following
clarifications.

Preserve ADR-004, ADR-007, ADR-008, ADR-009 and ADR-010.

Landsat:

- Validate real Landsat Level-1 pixel access during B1.
- Identify the authentication requirements of the approved
  data source.
- Request credentials only when required.
- Never version credentials or expose access tokens.
- Do not claim successful execution without real data.

OpenStreetMap:

- Validate real data retrieval during B2.
- Preserve partitioned requests and completeness checks.
- Never silently discard missing features.
- Use approved configurable alternatives only.

Embeddings:

- Validate Clay v1.5 and the compatible global embedding
  database.
- Distinguish MCP connectivity from actual model and
  database availability.
- Do not create or populate a global embedding database
  without explicit scope approval.
- Do not replace missing dependencies with fabricated
  production data.

Partial execution:

- Missing similarity dependencies must not prevent B5
  from generating valid geospatial outputs.
- Preserve the incomplete similarity status defined
  in ADR-010.
- Clearly distinguish successful similarity analysis
  from incomplete or unavailable analysis.
- Preserve the documented partial execution category.

An incomplete similarity analysis must not be reported
as successful completion of the course embedding
requirement.

---

## Q4. [Entrega] O que mais preocupa você nesta construção, para tratarmos cedo?

Os riscos identificados são:

1. Acesso autenticado aos pixels Landsat.
2. Volume de feições e estabilidade da fonte do OpenStreetMap.
3. Existência de Clay v1.5 e de uma base global de embeddings.
4. Cobertura de testes de 80% com dados reais pesados.

A. Os quatro riscos acima cobrem as minhas preocupações.

B. Há outra preocupação (descreva em Other).

X. Other (please specify)

[Answer]: A

The four identified risks adequately cover the main
technical concerns.

Apply the following mitigation strategies:

- Start with the approved small walking skeleton area.
- Validate real external dependencies incrementally.
- Avoid unnecessary downloads and repeated requests.
- Preserve reproducible execution evidence.
- Keep credentials and tokens outside version control.
- Use sanitized logs and error messages.
- Keep the application locally executable.
- Avoid unnecessary architecture and infrastructure.
- Minimize repeated AI-DLC review cycles for cosmetic
  issues.

Preserve the approved testing strategy:

- pytest.
- Hypothesis.
- pytest-cov.
- Black.
- Ruff.
- Minimum 80% line coverage in src/.

Use deterministic fixtures and generated test inputs
for unit and property-based tests.

Separate external integration tests from the normal
offline automated test suite.

Use real data for the walking skeleton and the relevant
end-to-end integration validations.

Synthetic data is permitted only in automated tests,
never as an undisclosed substitute for production data.

---

## AWS Skill Builder Course Alignment

Preserve the original AWS Skill Builder GeoAI course
task decomposition.

| Task | Description | Bolt |
|---|---|---|
| T1 | Define AOI input schema and validation | B1 |
| T2 | Implement STAC search for thermal scenes | B1 |
| T3 | Implement vector query for land use and buildings | B2 |
| T4 | Compute LST from thermal bands | B1 |
| T5 | Aggregate temperature values to H3 grid | B3 |
| T6 | Spatial join and land cover classification | B3 |
| T7 | Detect and cluster heat islands | B3 |
| T8 | Generate embeddings for top clusters | B4 |
| T9 | Search for global similar patterns | B4 |
| T10 | Generate output report and heatmap | B5 |

Preserve the documented differences between the original
course architecture and the approved hybrid implementation.

Maintain the approved H3 adjacency-based clustering
instead of introducing DBSCAN without approval.

During the appropriate Code Generation Planning stages,
generate or incrementally maintain the consolidated
tasks.md with:

- Task identifiers and descriptions.
- Associated Units and Bolts.
- Requirement and user story traceability.
- Task dependencies.
- Sequential and parallel execution opportunities.
- Acceptance criteria.
- Technical validation prerequisites.
- Automated testing tasks.
- Actual completion status.

Preserve the four approved property-based testing
references from the AWS course:

1. H3 index roundtrip consistency.
2. CRS transformation roundtrip tolerance.
3. NDVI valid range.
4. Spatial join cardinality or equivalent approved
   classification invariants.

Preserve their approved component ownership and
traceability.

Do not mark tasks as completed before implementation
and verification.

---

## General Instructions

- Preserve ADR-001 through ADR-010.
- Preserve all approved requirements and user stories.
- Preserve the eleven approved contracts.
- Preserve the five Units and five Bolts.
- Preserve the approved hybrid MCP architecture.
- Preserve the walking skeleton-first strategy.
- Preserve local execution.
- Preserve H3 resolution 9.
- Preserve Clay v1.5 as the required foundation model.
- Preserve the approved partial execution behavior.
- Preserve the original AWS Skill Builder course references.
- Preserve the Hypothesis testing strategy.
- Preserve the minimum 80% line coverage.
- Do not introduce new business functionality.
- Do not implement production code during Delivery Planning.
- Prioritize practical construction after Inception.
- Wait for explicit human approval at the next gate.

---