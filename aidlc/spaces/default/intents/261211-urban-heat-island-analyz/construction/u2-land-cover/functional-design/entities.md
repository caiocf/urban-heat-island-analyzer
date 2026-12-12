# Entidades — U2 `u2-land-cover` (Uso do solo e OpenStreetMap)

## Sources

- `unit-of-work.md` (U2), `unit-of-work-story-map.md` (US4.1) e `stories.md` (AC4.1.1 a AC4.1.3).
- `contract-summary.md`: schema de U2 (`LandCoverLayer`, `TileRecord`), contratos C1, C3, C7, C8 e C11.
- `components.md` (`LandCoverProvider`) e `requirements.md` (FR4.1 a FR4.4, FR4.6, FR9.6). `decisions.md`: ADR-004, ADR-009, ADR-011.
- Reutiliza de U1: `AreaDefinition`, `RunContext`, `ProvenanceEntry`, `PipelineStageError`, o módulo único de CRS (D4).

## Modelo de entidades

```yaml
entities:
  - name: LandCoverLayer
    owner: LandCoverProvider
    description: Uso do solo e edificações da área, recortados e no CRS de destino. Só é devolvida completa.
    attributes:
      layer_id: "str; obrigatório; hash determinístico de area_id, target_crs e consulta"
      land_use_polygons: "FeatureCollection; geometrias Polygon ou MultiPolygon em target_crs; propriedade obrigatória land_cover_class"
      building_footprints: "FeatureCollection; geometrias em target_crs; land_cover_class=building"
      query: "Mapping[str, str]; fonte (geo-vector ou overpass), camadas, tamanho das partes; sem credenciais"
      extracted_at: "datetime UTC; obrigatório"
      tile_log: "Sequence[TileRecord]; obrigatório"
      completeness_status: "Literal complete; único valor"
      source_notes: "Sequence[str]"
      data_origin: "Literal real | synthetic; obrigatório; synthetic só no modo --demo-synthetic (ADR-011)"
      reference: "AreaDefinition.area_id"
    constraints:
      - "toda feição tem geometria válida, não vazia e recortada pela área"
      - "nenhuma feição duplicada (mesmo osm_type e osm_id)"
    relationships:
      - {target: AreaDefinition, cardinality: "N:1", direction: "referencia area_id"}

  - name: TileRecord
    owner: LandCoverProvider (tipo de fronteira de U2)
    description: Registro de uma parte pedida à fonte.
    attributes:
      tile_id: "str; obrigatório; z-x-y ou caminho de subdivisão, por exemplo t0.2.1"
      layer: "Literal land_use | building"
      feature_count: "int; maior ou igual a 0"
      status: "Literal complete | subdivided; dentro de LandCoverLayer.tile_log. Em PipelineStageError.detail, a parte que falhou aparece no campo separado failed_tile (tile_id, layer, motivo), nunca no tile_log devolvido"
    relationships: []

  - name: TileRequest
    owner: LandCoverProvider (valor interno, não atravessa fronteira)
    description: Parte a pedir, com bbox em WGS84 e nível de subdivisão.
    attributes:
      tile_id: "str"
      bbox: "tuple[float, float, float, float]; WGS84"
      depth: "int; 0 a max_subdivision_depth"
      layer: "Literal land_use | building"
    relationships: []
```

## Resumo

U2 é dono de `LandCoverLayer` e `TileRecord` (aprovados em Contract Design) e do valor interno `TileRequest`. `data_origin` foi acrescentado a `LandCoverLayer` pela ADR-011, como em U1, para que dados sintéticos do modo de demonstração sejam sempre identificados. A tabela de classes de uso do solo (`land_cover_class`) fica em `rules.md`.
