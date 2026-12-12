# Plano e Perguntas de Units Generation — Urban Heat Island Analyzer

Este estágio agrupa os dez componentes aprovados em Units de trabalho (partes que podem ser construídas e testadas uma de cada vez) e define só quem depende de quem. A ordem de entrega e o caminho crítico são decididos depois, em Delivery Planning. Nenhuma funcionalidade nova entra, e nada de código é escrito aqui.

Fontes: `components.md` e `decisions.md` (ADR-001 a ADR-010), `requirements.md`, `stories.md` e as práticas da equipe (walking skeleton primeiro, test-after, 80% de cobertura em `src/`).

## Proposta resumida

Cinco Units, todas dentro de um único pacote Python executado por uma CLI local. O primeiro Unit é o walking skeleton: a menor fatia que roda de ponta a ponta com dados reais.

| Unit | Diretório | Componentes | Histórias | Depende de | Pré-requisito técnico |
|---|---|---|---|---|---|
| U1 | `u1-skeleton-lst` | `PipelineCli` (mínimo), `RunContext`, `AreaOfInterest`, `LandsatSceneSelector`, `LstCalculator`, `OutputWriter` (PNG e resumo do corte) | US1.1, US2.1, US3.1, US9.1 | nenhum | OQ1: acesso aos pixels Landsat de nível 1 |
| U2 | `u2-land-cover` | `LandCoverProvider` | US4.1 | U1 | Validação real do `geo-vector` (ADR-004) |
| U3 | `u3-heat-islands` | `HeatIslandDetector` | US5.1 | U1, U2 | nenhum |
| U4 | `u4-similarity` | `SimilaritySearch` | US7.1 | U3 | OQ2: Clay v1.5 e base global de embeddings |
| U5 | `u5-report-outputs` | `OutputWriter` (saídas finais), `MitigationAdvisor`, `PipelineCli` (pipeline completo) | US6.1, US8.1, US9.1 | U3, U4 | nenhum |

Dependências em uma só direção: U2 usa o `RunContext` de U1; U3 usa a LST de U1 e a cobertura de U2; U4 usa as ilhas de U3; U5 usa as ilhas de U3 e os resultados de similaridade de U4.

---

## Q1. [Arquitetura] Qual divisão em Units você prefere?

O corte define quantas partes existem, o que cada uma entrega e quão fácil é testá-las sozinhas.

A. Cinco Units por fatia do pipeline, com U1 como walking skeleton (a proposta acima). Acompanha as histórias e deixa os pré-requisitos técnicos (OQ1, validação do `geo-vector`, OQ2) em Units separados.

B. Dez Units, um por componente. Mais fino, mas o primeiro Unit seria só fundação, sem rodar de ponta a ponta, e a lista de dependências cresce.

C. Três Units grossos: coleta e LST, análise, saídas e similaridade. Menos partes, mas o Unit de análise juntaria uso do solo, H3, ilhas e embeddings, que têm pré-requisitos e riscos diferentes.

X. Other (please specify)

[Answer]: A

Approve the proposed five-unit architecture.

- U1: Walking Skeleton and Land Surface Temperature.
- U2: Land Cover and OpenStreetMap integration.
- U3: H3 aggregation and Heat Island Detection.
- U4: Geospatial Embeddings and Global Similarity.
- U5: Report, Mitigation Recommendations and Final Outputs.

Preserve the walking skeleton as the first delivery milestone.

Validate real Landsat data access in U1 before claiming
successful end-to-end execution.

Validate real OpenStreetMap data retrieval in U2.

Validate Clay v1.5 and the compatible global embedding
database in U4.

Preserve the hybrid architecture approved in ADR-009.

Preserve the partial execution behavior approved in ADR-010.

U5 must consume the similarity execution status from U4,
but successful similarity results must not be a mandatory
condition for generating valid geospatial outputs.

If U4 cannot complete because of unavailable dependencies,
U5 must preserve the available outputs and report the
incomplete similarity analysis.

Do not fabricate embeddings, temperatures or similarity
results.

Maintain traceability to the approved requirements,
user stories and the seven original course requirements.

---

## Q2. [Arquitetura] Como os Units são empacotados?

A aplicação é uma única CLI local. Os Units podem ser só fronteiras de construção e de teste dentro de um pacote, ou pacotes separados.

A. Um único pacote Python e um único processo. Cada Unit é um conjunto de módulos e de testes em uma pasta própria do pacote, e a CLI os junta. Sem serviços separados.

B. Um pacote Python instalável por Unit, com a CLI em um pacote à parte. Mais isolado, mas mais arquivos de empacotamento sem necessidade para uma CLI local.

X. Other (please specify)

[Answer]: A

Use a single modular Python package with one application
CLI entry point.

- Organize components into cohesive Python modules.
- Maintain clear component boundaries.
- Keep automated tests independently executable.
- Reuse the shared RunContext.
- Reuse the MCP client integration layer.
- Avoid duplicated implementations between U1 and U5.
- Preserve local execution.
- Do not introduce microservices.
- Do not create separately deployable application services.
- Do not introduce unnecessary infrastructure.

The application must remain independent of the Kiro IDE
during runtime.

External MCP servers may execute as separate subprocesses
managed through the approved MCP integration layer.

The Units represent construction and testing boundaries,
not separate deployed applications.

---

## Q3. [Arquitetura] Quais são os tipos (kinds) dos Units?

O tipo diz que documentos de projeto cada Unit recebe na construção: `service` é um executável implantado, `library` é código reutilizável sem execução própria, e um Unit sem tipo recebe todos os documentos.

A. U1 e U5 como `service` (os que contêm a CLI) e U2, U3 e U4 como `library` (código chamado pela CLI, sem execução própria). Menos documentação para as bibliotecas.

B. Todos como `service`. Mais documentação por Unit, sem ganho claro para os módulos internos.

X. Other (please specify)

[Answer]: A

Use the following Unit kinds:

| Unit | Kind | Responsibility |
|---|---|---|
| U1 | service | Initial executable walking skeleton |
| U2 | library | Land cover retrieval and preparation |
| U3 | library | Geospatial analysis and heat island detection |
| U4 | library | Embedding generation and similarity search |
| U5 | service | Complete CLI orchestration and final outputs |

The service classification is only an AI-DLC construction
and documentation classification.

U1 and U5 represent incremental development of the same
CLI application, not two separate services.

All Units must remain within a single Python application.

---

## AWS Skill Builder Course Alignment

### Stage 4 — Task Decomposition

During Delivery Planning and Code Generation Planning,
preserve the task decomposition approach presented in
the AWS Skill Builder GeoAI course.

The original course defines the following tasks:

| Task | Description | Dependencies |
|---|---|---|
| T1 | Define AOI input schema and validation | None |
| T2 | Implement STAC search for thermal scenes | T1 |
| T3 | Implement vector query for land use and buildings | T1 |
| T4 | Compute LST from thermal bands | T2 |
| T5 | Aggregate temperature values to H3 grid | T4 |
| T6 | Spatial join LST and land cover | T3, T5 |
| T7 | Detect and cluster heat islands | T6 |
| T8 | Generate embeddings for top clusters | T7 |
| T9 | Search for global similar patterns | T8 |
| T10 | Generate output report and heatmap | T7, T9 |

This table represents the original course task sequence,
with T7 described generically to accommodate the
approved H3 adjacency clustering approach.

### Mapping to AI-DLC Units

| Unit | Course Tasks |
|---|---|
| U1 | T1, T2, T4 and initial output generation |
| U2 | T3 |
| U3 | T5, T6, T7 |
| U4 | T8, T9 |
| U5 | T10 and final CLI integration |

Preserve the approved walking skeleton-first strategy.

Identify independent tasks that may be executed in parallel
without violating the approved Unit dependencies.

Document the differences between the original course
task sequence and the approved AI-DLC architecture.

At the appropriate planning stage, generate a consolidated
`tasks.md` containing:

- Task identifiers.
- Task descriptions.
- Responsible Units and components.
- Requirement and user story traceability.
- Dependencies.
- Sequential and parallel execution opportunities.
- Technical validation prerequisites.
- Acceptance criteria.
- Automated testing tasks.
- Completion status.

Preserve the native AI-DLC planning artifacts.

Do not mark implementation tasks as completed before
their actual implementation and validation.

---

## Testing Strategy — Property-Based Testing

The AWS Skill Builder GeoAI course introduces
Property-Based Testing using the Python Hypothesis
framework.

Include this testing approach in the relevant future
Construction and Code Generation Planning stages.

Preserve the approved test-after strategy.

Use:

- pytest for automated testing.
- Hypothesis for property-based testing.
- pytest-cov for line coverage measurement.
- Black for code formatting.
- Ruff for linting.

Maintain the approved minimum 80% line coverage in `src/`.

### Property 1 — H3 Index Roundtrip Consistency

For valid geographic coordinates and supported H3
resolutions:

1. Convert the geographic coordinate into an H3 cell.
2. Retrieve the center of the H3 cell.
3. Convert the center coordinate back into an H3 cell.
4. Verify that the reconstructed cell equals the
   original cell.

Include H3 resolution 9, which is required by the
application.

Use the full supported resolution range only if the
tested indexing function supports it.

Responsible Unit: U3.

### Property 2 — CRS Transformation Roundtrip

For valid coordinates within the supported UTM domain:

1. Transform geographic coordinates from EPSG:4326
   into an appropriate UTM CRS.
2. Transform the projected coordinates back into
   EPSG:4326.
3. Verify that the recovered coordinates match the
   original coordinates within numerical tolerance.

Use the course reference tolerance of 1e-8 degrees
where appropriate.

Preserve longitude and latitude axis ordering.

Responsible Units: U1 and U3, according to the actual
ownership of coordinate transformation functions.

### Property 3 — NDVI Valid Range

For finite, non-negative NIR and RED reflectance values
with a strictly positive denominator:

NDVI = (NIR - RED) / (NIR + RED)

Verify that:

-1.0 <= NDVI <= 1.0

Test the actual application implementation.

Handle zero denominators, invalid pixels and missing
data according to the approved requirements.

Responsible Unit: U1.

### Property 4 — Spatial Join Cardinality

For a pair-producing inner spatial join:

- The result must not contain more matching pairs
  than the product of both input collection sizes.
- If there are no spatial matches, the result must
  contain zero matching pairs.

Validate the actual spatial predicate used by the
application.

If the final implementation uses local spatial
classification rather than an explicit inner join,
document the difference and test the equivalent
classification invariants without introducing an
unnecessary join operation.

Responsible Unit: U3.

### Hypothesis Execution Settings

- Use 100 generated examples per property initially.
- Support an extended testing profile with up to
  1000 generated examples per property.
- Use Hypothesis shrinking to simplify failing examples.
- Keep property-based tests deterministic where practical
  and reproducible when failures occur.
- Keep property-based tests independent of external
  network services wherever possible.
- Test actual application functions rather than
  duplicating production logic inside tests.

Use synthetic inputs and fixtures only for testing.

Do not use synthetic data as a silent replacement for
real data in application executions.

Property-based tests do not replace integration tests
with real external dependencies.

---

## General Instructions

- Preserve the approved Domain Design.
- Preserve `design.md` and both MCP Tool Usage Matrices.
- Preserve ADR-001 through ADR-010.
- Preserve the approved requirements and nine user stories.
- Preserve the five-unit construction strategy.
- Preserve the original course references.
- Preserve the default Denver metropolitan area.
- Preserve the walking skeleton bounding box of
  0.05 × 0.05 degrees.
- Preserve H3 resolution 9.
- Preserve H3 adjacency clustering.
- Preserve Clay v1.5 as the required foundation model.
- Preserve the approved GeoJSON, PNG and report outputs.
- Preserve the approved partial execution behavior.
- Maintain explicit technical validation prerequisites.
- Do not introduce additional business functionality.
- Do not implement production code during Units Generation.
- Wait for explicit human approval at the next gate.

---