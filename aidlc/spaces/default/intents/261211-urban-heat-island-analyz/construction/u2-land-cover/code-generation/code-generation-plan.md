# Plano de geração de código — U2 `u2-land-cover`

## Summary

- Builds: `LandCoverProvider` (uso do solo e edificações do OpenStreetMap em partes, com deduplicação, classificação, recorte e reprojeção) e seus adaptadores `geo-vector` e Overpass, mais a fonte sintética rotulada do modo de demonstração.
- Touches: `src/urban_heat_island/land_cover.py`, `src/urban_heat_island/adapters/vector_mcp.py`, `src/urban_heat_island/adapters/overpass_direct.py`, `src/urban_heat_island/demo_synthetic.py`, `src/urban_heat_island/config.py`, `src/urban_heat_island/wiring.py`, `tests/test_land_cover.py`, `tests/test_vector_adapters.py`, `tests/integration/test_real_osm.py`, `tests/fixtures/osm/`.
- Tests: cerca de 30 testes unitários e de contrato sem rede, com uma propriedade Hypothesis de reprojeção, mais 1 teste de integração real adiado (ADR-011).

## Sources

`functional-spec.md`, `rules.md` (BR6.1 a BR6.9) e `entities.md` de U2; `contract-summary.md` (C1, C3, C7, C8, C11); `unit-of-work.md` (U2); `requirements.md` (FR4.1 a FR4.4, FR4.6, FR9.6); `decisions.md` (ADR-004, ADR-011). Reutiliza de U1: `RunContext`, `call_with_policy`, redação, `crs`, `errors`, `demo_synthetic`. NFR e pilha: os de U1 (NFR Requirements, NFR Design e Infrastructure Design de U2 foram pulados com justificativa).

## Regras de execução

- Nenhuma chamada real ao OpenStreetMap, `geo-vector` ou Overpass nesta geração: a validação real está adiada (ADR-011). O teste de integração real é escrito, marcado `integration` e aparece como `skipped` sem execução explícita, nunca como aprovado.
- Dados sintéticos só no modo `--demo-synthetic`, rotulados; respostas gravadas só em `tests/fixtures/`.
- Sem operação de nuvem paga.

## Passos

- [x] **Passo 1: Configuração.** Em `config.py`, acrescentar `[backend] vector` (`mcp` padrão, `overpass`) e `[land_cover]` (`tile_size_deg` 0,01, `max_features` 2.000, `max_subdivision_depth` 4, `max_requests_per_layer` 2.000). Rastreia: BR6.1, BR6.2.
- [x] **Passo 2: Porta e adaptadores: implementar.** `VectorSourcePort` com `data_origin` e `fetch(bbox, layer, max_features) -> FeatureBatch`; `adapters/vector_mcp.py` (`geo-vector` `vector_features`, detecção de limite excedido, propriedades `osm_type` e `osm_id`); `adapters/overpass_direct.py` (`httpx`, Overpass QL, timeout e tentativas pela política de U1). Ligação em `wiring.py`. Rastreia: BR6.1, BR6.8.
- [x] **Passo 3: Porta e adaptadores: testes.** Respostas gravadas: sucesso, limite excedido, erro de servidor, resposta inválida, sem `osm_id`.
- [x] **Passo 4: `LandCoverProvider`: implementar.** Partes e subdivisão, teto de chamadas, junção com `unary_union` por `(osm_type, osm_id)` e reserva por hash, classificação por tag, `make_valid`, descarte contado de pontos e linhas, recorte pela área, reprojeção por `crs.transform_geometry`, contadores em `RunContext.record.counts`, procedência, `failed_tile` em `detail`, recusa de porta sintética na execução real. Rastreia: BR6.2 a BR6.8.
- [x] **Passo 5: `LandCoverProvider`: testes.** Subdivisão, limite na profundidade máxima, feição na borda entre partes, deduplicação pelos dois caminhos, cada classe, geometria inválida, recorte, camada vazia, fonte indisponível, teto de chamadas, determinismo e propriedade Hypothesis de reprojeção de geometria (ida e volta, tolerância 1e-8 grau).
- [x] **Passo 6: Modo sintético de U2.** `demo_synthetic.SyntheticVectorSource`: polígonos e edificações determinísticos, `data_origin=synthetic`, nota `SINTÉTICO, NÃO É OBSERVAÇÃO REAL`. Testes do rótulo e da recusa na execução real. Rastreia: BR6.9.
- [x] **Passo 7: Teste de integração real (escrito, execução adiada).** `tests/integration/test_real_osm.py` com marcador `integration`, pulado sem opt-in explícito. Rastreia: AC4.1.1, ADR-011.
- [x] **Passo 8: Documentação.** Seção do OpenStreetMap no `README.md` (configuração, dependências não validadas, como validar depois), atualização do `tasks.md` (T3), `code-summary.md` e `source-manifest.json`.

## Testing Contract

```json
{
  "version": 1,
  "methodology": "test-after",
  "source": "team",
  "ordering": "implement each component layer, then write and run that layer's tests.",
  "scope": "classic",
  "test_strategy": "standard",
  "project_type": "greenfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    },
    {
      "layer": "team",
      "text": "Adotamos a abordagem **test-after** como padrão para este projeto de ciência de dados\ngeoespacial: o código de produção é implementado primeiro; os testes são escritos e\nexecutados em seguida.\n\n- **Methodology**: test-after\n- **Methodology evidence**: Team chose test-after for this data-science pipeline; external APIs (NASA EarthData) and large raster datasets make writing failing tests before stable pipeline code costly.\n- **Ordering**: implement each component layer, then write and run that layer's tests.\n- **Cobertura mínima**: piso de 80% de cobertura de linhas no código de lógica de\n  negócio (módulos em `src/`); o pipeline de CI falha se a cobertura regredir abaixo\n  desse piso. Código de exploração em notebooks não está sujeito ao piso obrigatório.\n- **Ferramentas**: pytest como executor de testes; coverage.py para medição de cobertura\n  de linhas; relatório integrado ao GitHub Actions.\n- **Tipos de teste**:\n  - Unitários: funções de cálculo de LST, transformações de índice H3, lógica de\n    clustering com dados de entrada fixos (fixtures determinísticas).\n  - De integração: chamadas reais à API Landsat/USGS sobre um conjunto de dados pequeno\n    e estável (fixture geográfica de bounding box reduzido).\n- **Execução em CI**: a suite completa roda a cada push para `main`.\n\n---"
    }
  ],
  "obligations": {
    "strategy": "standard",
    "strategy_volume": [
      "Five to eight tests per component.",
      "Unit tests plus integration tests for key boundaries.",
      "Add E2E, performance, or security tests when requirements demand them."
    ],
    "scope_floor": [
      "Keep the existing test suite green.",
      "This scope adds no extra new-test floor beyond the selected test strategy."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "test-after",
    "runner_step": "Bootstrap the minimal test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Bootstrap the minimal test runner/configuration and record the exact unit-scoped command.",
      "Data model / database behavior - implement.",
      "Data model / database behavior - write and run its tests after implementation.",
      "Repository / data access - implement.",
      "Repository / data access - write and run its tests after implementation.",
      "Business logic - implement.",
      "Business logic - write and run its tests after implementation.",
      "API / endpoint - implement.",
      "API / endpoint - write and run its tests after implementation.",
      "Frontend behavior - implement.",
      "Frontend behavior - write and run its tests after implementation.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:ee41c692860b4c9be98a1d791eb916726f739079be9e89b973b4cc6d77d12721",
  "contract_sha256": "sha256:848ea0e0df4e7caa8a6014fdfd7d4f057128829213fc8da07ba98615b78ccdef"
}
```
