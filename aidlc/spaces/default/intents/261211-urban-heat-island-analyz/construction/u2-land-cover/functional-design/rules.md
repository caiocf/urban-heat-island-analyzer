# Regras de negócio — U2 `u2-land-cover`

## Sources

- `requirements.md` (FR4.1 a FR4.4, FR4.6, FR9.6), `stories.md` (US4.1), `unit-of-work.md` (U2).
- `contract-summary.md` (C1, C3, C7, C8, C11) e `decisions.md` (ADR-003, ADR-004, ADR-009, ADR-011).

## Regras

```yaml
rules:
  - id: BR6.1
    statement: As duas camadas vêm do OpenStreetMap, preferindo geo-vector.
    category: policy
    applies_to: LandCoverProvider
    trigger: Etapa land-cover.
    logic: "Pedir a camada land_use (tags landuse, leisure, natural, amenity com área) e a camada building (tag building) pela porta de dados vetoriais. Por padrão usar geo-vector vector_features; IF configuração explícita [backend] vector = 'overpass' THEN usar a Overpass API direta e registrar no relatório."
    on_violation: Não se aplica.
    source: FR4.1, FR4.2, FR4.3, ADR-003
  - id: BR6.2
    statement: Pedidos limitados por parte e por camada, com subdivisão.
    category: constraint
    applies_to: LandCoverProvider
    trigger: Recuperação de dados.
    logic: "Dividir o bbox da área em partes de tile_size_deg (padrão 0,01 grau). Para cada parte e camada, pedir à fonte com o limite de feições configurado (padrão 2.000). IF a resposta indica limite excedido THEN dividir a parte em 4 e repetir, até max_subdivision_depth (padrão 4); registrar a parte original como subdivided. Os valores definitivos são confirmados na validação real (ADR-004, adiada por ADR-011)."
    on_violation: Parte que não pode ser recuperada na profundidade máxima faz a etapa falhar (BR6.4).
    source: FR4.1, ADR-004
  - id: BR6.3
    statement: Junção sem duplicatas.
    category: calculation
    applies_to: LandCoverProvider
    trigger: Fim da recuperação.
    logic: "Juntar as feições de todas as partes de cada camada; manter uma só feição por (osm_type, osm_id). Sem osm_id, usar o hash da geometria normalizada (6 casas). Ordenar por (osm_type, osm_id) para que a saída seja determinística."
    on_violation: Não se aplica.
    source: FR4.1, ADR-004, NFR1
  - id: BR6.4
    statement: Nunca truncar em silêncio; camada só é devolvida completa.
    category: validation
    applies_to: LandCoverProvider
    trigger: Qualquer parte não recuperada.
    logic: "IF alguma parte termina em erro, sem resposta depois das tentativas, ou excede o limite na profundidade máxima THEN lançar PipelineStageError(stage=land-cover) com o tile_log da falha em detail. O limite de feições nunca é aumentado para esconder um corte. Uma camada vazia (zero feições em todas as partes respondidas sem erro) é válida e completa."
    on_violation: Código de saída 1.
    source: FR4.1, ADR-004
  - id: BR6.5
    statement: Classificação de cada feição em uma classe de uso do solo.
    category: calculation
    applies_to: LandCoverProvider
    trigger: Preparação das feições.
    logic: "land_cover_class: building quando a tag building existe; senão o primeiro casamento da tabela em ordem: landuse=residential para residential; landuse=commercial ou retail para commercial; landuse=industrial para industrial; landuse=grass, meadow, forest ou leisure=park, garden ou natural=wood, scrub, grassland para vegetation; natural=water ou landuse=reservoir para water; landuse=farmland ou farmyard para agriculture; demais valores para other. Classe unclassified nunca é atribuída a uma feição (é a área sem polígono, calculada em U3)."
    on_violation: Não se aplica.
    source: FR4.4
  - id: BR6.6
    statement: Geometrias recortadas pela área e no CRS dos dados térmicos.
    category: calculation
    applies_to: LandCoverProvider
    trigger: Preparação das feições.
    logic: "Converter cada geometria OSM (WGS84) em geometria shapely válida (make_valid quando necessário), descartar pontos e linhas contando-os em counts.land_cover_non_polygon_dropped, recortar pela geometria da área de interesse e reprojetar para target_crs (LstRaster.crs) pelo módulo único de CRS de U1. Geometria vazia depois do recorte é descartada e contada em counts.land_cover_clipped_out."
    on_violation: Geometria que não pode ser tornada válida é descartada e contada em counts.land_cover_invalid; nunca silenciosamente.
    source: FR4.4, AC4.1.2, ADR-009
  - id: BR6.7
    statement: Procedência registrada.
    category: policy
    applies_to: LandCoverProvider, RunContext
    trigger: Fim da etapa.
    logic: "Registrar ProvenanceEntry(source_kind=openstreetmap) com a fonte, as camadas, o tamanho das partes, a data e hora UTC da extração e as contagens por camada e por parte."
    on_violation: Não se aplica.
    source: FR4.6, NFR2
  - id: BR6.8
    statement: Fonte indisponível falha nomeando a etapa, sem dados simulados.
    category: validation
    applies_to: LandCoverProvider
    trigger: geo-vector ou Overpass inacessível, recusando ou com resposta inválida depois das tentativas.
    logic: "THEN PipelineStageError(stage=land-cover, category=source_unavailable) com a fonte nomeada e a ação sugerida (por exemplo, configurar [backend] vector = 'overpass'). Nunca usar dados sintéticos na execução real (ADR-011)."
    on_violation: Código de saída 1.
    source: AC4.1.3, FR9.6
  - id: BR6.9
    statement: Modo de demonstração sintética para U2.
    category: policy
    applies_to: LandCoverProvider
    trigger: --demo-synthetic.
    logic: "Gerar polígonos e edificações sintéticos determinísticos dentro da área, com data_origin=synthetic, query.source=SYNTHETIC-DEMO e source_notes com o rótulo SINTÉTICO, NÃO É OBSERVAÇÃO REAL. A execução real recusa uma porta sintética: o LandCoverProvider confere a origem da porta no início de load e lança PipelineStageError(stage=land-cover, category=validation)."
    on_violation: Teste de contrato falha sem o rótulo.
    source: ADR-011
```

## Resumo das regras

| Regra | Tema |
|---|---|
| BR6.1 a BR6.4 | Fonte, partes, junção e completude |
| BR6.5 a BR6.6 | Classes de uso do solo e preparação das geometrias |
| BR6.7 a BR6.9 | Procedência, falha da fonte e modo sintético |
