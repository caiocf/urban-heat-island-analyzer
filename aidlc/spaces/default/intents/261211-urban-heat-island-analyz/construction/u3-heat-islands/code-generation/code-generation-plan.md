# Plano de geração de código — U3 `u3-heat-islands`

## Summary

- Builds: `HeatIslandDetector` (agregação da LST em células H3 res 9, limiar média mais 2 desvios, cobertura dominante e participações por classe sem dupla contagem, ilhas por adjacência H3, atributos, ranking determinístico e origem dos dados), mais a ligação no pipeline e a saída sintética rotulada do modo de demonstração.
- Touches: `pyproject.toml`, `requirements.lock`, `src/urban_heat_island/heat_islands.py`, `src/urban_heat_island/config.py`, `src/urban_heat_island/wiring.py`, `tests/test_heat_islands.py`, `tests/test_heat_islands_properties.py`, `README.md`.
- Tests: cerca de 25 testes unitários sem rede com rasters e polígonos determinísticos, mais as propriedades Hypothesis 1 (ida e volta H3) e 4 (cardinalidade e áreas da junção espacial).

## Sources

`functional-spec.md`, `rules.md` (BR7.1 a BR7.10) e `entities.md` de U3; `contract-summary.md` (C2, C3, C4, C5); `unit-of-work.md` (U3); `requirements.md` (FR4.4, FR4.5, FR4.7, FR4.8, FR5.1 a FR5.9, FR9.1, FR9.2, FR9.5); `decisions.md` (ADR-002, ADR-009, ADR-011). Reutiliza de U1 `LstRaster`, `RunContext`, `crs`, `errors` e procedência; de U2 `LandCoverLayer`. NFR e pilha: os de U1 (NFR Requirements, NFR Design e Infrastructure Design de U3 foram pulados com justificativa).

## Regras de execução

- Cálculo local, sem rede (ADR-009). `geo-index` não entra no caminho de execução.
- Nenhuma validação real é feita nesta geração (ADR-011). Entradas `synthetic` produzem resultado `synthetic`; nada sintético é apresentado como observação real.
- U3 não grava arquivos de saída (isso é de U5).
- Sem operação de nuvem paga.

## Passos

- [x] **Passo 1: Dependência e configuração.** Acrescentar `h3>=4,<5` em `pyproject.toml` e fixar a versão em `requirements.lock` (instalar no `.venv`). Em `config.py`, seção `[detection]` com `h3_resolution` 9 (fixo, validado) e `min_valid_cells` 30 (inteiro maior que 0). Rastreia: BR7.1, BR7.3.
- [x] **Passo 2: Tipos de fronteira.** Em `heat_islands.py`, dataclasses congeladas `HeatCell`, `HeatIsland` e `DetectionResult` conforme `entities.md`, incluindo `cover_shares` e `data_origin`. Rastreia: C2, C3, C4, C5.
- [x] **Passo 3: Agregação e limiar: implementar.** Leitura local da grade por `pixel_grid_ref` com rasterio, centros de pixel para WGS84 por `crs.transform_points`, `h3.latlng_to_cell`, média em precisão dupla, `excluded_cell_count` pelas células que recebem centro de pixel e nenhum pixel válido; média e desvio populacional; `threshold_unreliable` com menos de `min_valid_cells` ou desvio zero. Rastreia: BR7.1, BR7.2, BR7.3.
- [x] **Passo 4: Agregação e limiar: testes.** Agregação e exclusão, nodata ignorado, limiar estritamente maior, os dois casos de limiar não confiável com células preservadas.
- [x] **Passo 5: Cobertura por célula: implementar.** Polígono da célula no CRS da camada, regiões disjuntas por precedência (building com a união das duas fontes, depois classes em ordem alfabética), `shapely.STRtree`, áreas, `unclassified`, `cover_shares` com soma 1 e dominante com desempate alfabético. Rastreia: BR7.4.
- [x] **Passo 6: Cobertura por célula: testes.** Célula só `unclassified`, edificação nas duas camadas sem dupla contagem, polígonos OSM sobrepostos de classes diferentes, empate alfabético.
- [x] **Passo 7: Ilhas, atributos e ranking: implementar.** Componentes conexos por `h3.grid_disk(c, 1)`, `island_id`, `area_km2` por `h3.cell_area`, LST média ponderada, `lst_max`, `dominant_cover` e `cover_shares` da ilha, centroide WGS84, ranking por área, LST e id; estados `islands_detected` e `no_islands_detected`; pré-condição `statistics_available`, `data_origin` combinado (synthetic se qualquer entrada for synthetic), `ProvenanceEntry(local_computation)` com `divergent_origins`. Rastreia: BR7.5 a BR7.10.
- [x] **Passo 8: Ilhas, atributos e ranking: testes.** Duas ilhas separadas, ilha em anel, atributos, empates de área e de LST no ranking, nenhuma ilha, determinismo (duas execuções iguais), pré-condição violada, origem sintética e origens divergentes.
- [x] **Passo 9: Propriedades Hypothesis.** Propriedade 1: coordenada para célula para centro para célula igual em res 9. Propriedade 4: área por classe não passa da área da célula, soma das participações igual a 1, pares célula-polígono com interseção não passam de células vezes polígonos, célula sem polígono fica `unclassified`. Rastreia: AC5.1.1, AC5.1.3.
- [x] **Passo 10: Ligação e modo sintético.** Em `wiring.py`, chamar `HeatIslandDetector.detect` depois de U1 e U2 quando há estatística disponível; no modo `--demo-synthetic` o resultado carrega `data_origin=synthetic` e o rótulo `SINTÉTICO, NÃO É OBSERVAÇÃO DE SATÉLITE`. Teste da ligação sem rede. Rastreia: BR7.10, ADR-011.
- [x] **Passo 11: Documentação.** Seção de detecção de ilhas no `README.md`, atualização do `tasks.md` (T4), `code-summary.md` e `source-manifest.json`.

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
