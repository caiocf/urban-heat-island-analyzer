# Entidades — U3 `u3-heat-islands`

## Sources

- `contract-summary.md` (schema de U3: `HeatCell`, `HeatIsland`, `DetectionResult`; C2, C3, C4, C5), `components.md` (`HeatIslandDetector`), `unit-of-work.md` (U3) e `stories.md` (US5.1).
- Reutiliza de U1 `LstRaster`, `RunContext`, `crs` e de U2 `LandCoverLayer`. `decisions.md`: ADR-009, ADR-011.

## Modelo de entidades

```yaml
entities:
  - name: HeatCell
    owner: HeatIslandDetector
    attributes:
      h3_index: "str; resolução 9; único em DetectionResult.cells"
      lst_mean: "float; °C; média dos pixels válidos da célula"
      valid_pixel_count: "int; maior que 0"
      dominant_cover: "str; uma das classes de U2, unclassified ou building"
      is_hot: "bool"
      cover_shares: "Mapping[str, float]; participação em área por classe, soma 1 (tolerância 1e-6); usada por U5 (MitigationAdvisor)"
      reference: "LstRaster.lst_id e LandCoverLayer.layer_id"
  - name: HeatIsland
    owner: HeatIslandDetector
    attributes:
      island_id: "str; HI-<menor índice H3>"
      rank: "int; a partir de 1"
      cell_count: "int; maior que 0"
      area_km2: "float; 6 casas"
      lst_mean: "float; °C"
      lst_max: "float; °C"
      dominant_cover: "str"
      cover_shares: "Mapping[str, float]; participação em área por classe na ilha"
      centroid: "tuple[float, float]; longitude, latitude WGS84"
      cell_indexes: "Sequence[str]; ordenados"
  - name: DetectionResult
    owner: HeatIslandDetector (tipo de fronteira)
    attributes:
      cells: "Sequence[HeatCell]; ordenadas por h3_index"
      islands: "Sequence[HeatIsland]; ordenadas pelo ranking"
      status: "Literal islands_detected | no_islands_detected | threshold_unreliable"
      status_reason: "Literal insufficient_valid_h3_cells | zero_standard_deviation | None"
      valid_cell_count: "int"
      excluded_cell_count: "int"
      mean_lst: "float | None"
      std_lst: "float | None"
      data_origin: "Literal real | synthetic; synthetic quando qualquer entrada (LstRaster.data_origin ou LandCoverLayer.data_origin) é synthetic (BR7.10, ADR-011)"
```

## Resumo

U3 é dono de `HeatCell`, `HeatIsland` e `DetectionResult` (aprovados em Contract Design). `cover_shares` e `data_origin` são adições aditivas: a primeira dá a U5 a participação em área exigida pelas sugestões de mitigação (FR8.4), a segunda mantém a identificação de dados sintéticos (ADR-011).
