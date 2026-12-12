# Regras de negócio — U3 `u3-heat-islands`

## Sources

- `requirements.md` (FR4.4, FR4.5, FR4.7, FR4.8, FR5.1 a FR5.9, FR9.1, FR9.2, FR9.5), `stories.md` (US5.1: AC5.1.1 a AC5.1.8) e `unit-of-work.md` (U3).
- `contract-summary.md` (C2, C3, C4, C5: `HeatCell`, `HeatIsland`, `DetectionResult`) e `decisions.md` (ADR-002, ADR-009, ADR-011).
- Propriedades Hypothesis 1 (ida e volta do índice H3) e 4 (cardinalidade da junção espacial) de `unit-of-work.md`.

## Regras

```yaml
rules:
  - id: BR7.1
    statement: Os pixels válidos são agregados em células H3 de resolução 9.
    category: calculation
    applies_to: HeatIslandDetector
    trigger: detect recebe LstRaster com statistics_available verdadeiro.
    logic: "Ler a grade local já gravada por U1 em pixel_grid_ref com rasterio (arquivo local; RasterReaderPort é só para leitura remota de U1). Para cada pixel da grade, válido ou não, converter o centro do pixel do CRS do raster para WGS84 por crs.transform_points e obter a célula H3 res 9 (h3.latlng_to_cell). Por célula: lst_mean é a média em precisão dupla dos pixels válidos (diferentes de nodata), valid_pixel_count é a contagem. Pixels inválidos não contam na média. Uma célula sem pixel válido não existe na saída; excluded_cell_count conta as células que recebem pelo menos um centro de pixel da grade e nenhum pixel válido. A grade de U1 já está recortada à área (pixels fora dela são nodata), por isso detect não precisa da AreaDefinition."
    on_violation: Não se aplica.
    source: FR5.1, FR9.5, AC5.1.1
  - id: BR7.2
    statement: Limiar estatístico média mais 2 desvios.
    category: calculation
    applies_to: HeatIslandDetector
    trigger: Células agregadas.
    logic: "mean_lst e std_lst (desvio padrão populacional, ddof=0) sobre os lst_mean das células válidas. is_hot quando lst_mean é maior que mean_lst mais 2 vezes std_lst (estritamente maior)."
    on_violation: Não se aplica.
    source: FR5.2, FR5.3, AC5.1.1
  - id: BR7.3
    statement: Limiar não confiável com menos de 30 células ou desvio zero.
    category: validation
    applies_to: HeatIslandDetector
    trigger: Antes de aplicar o limiar.
    logic: "IF valid_cell_count menor que 30 THEN status=threshold_unreliable, status_reason=insufficient_valid_h3_cells; ELSE IF std_lst igual a 0 THEN status=threshold_unreliable, status_reason=zero_standard_deviation. Em ambos, is_hot falso em todas as células, islands vazia, cells preservada. O mínimo 30 é configurável ([detection] min_valid_cells), padrão 30."
    on_violation: Não se aplica.
    source: FR9.2, AC5.1.8
  - id: BR7.4
    statement: Cobertura dominante pela maior área, com unclassified e building.
    category: calculation
    applies_to: HeatIslandDetector
    trigger: Classificação de cada célula.
    logic: "Polígono da célula (h3.cell_to_boundary, em WGS84) reprojetado para o CRS projetado da LandCoverLayer; sua área nesse CRS é a área de referência da célula. Atribuição sem sobreposição, por precedência: (1) building, a união de building_footprints com os polígonos de land_use de classe building; (2) as demais classes de land_use em ordem alfabética de rótulo, cada uma com a união dos seus polígonos menos a área já atribuída às classes anteriores. Cada área por classe é a interseção da célula com essa região disjunta, então a soma não passa da área da célula mesmo com polígonos OSM sobrepostos (U2 não dissolve). A área restante da célula conta como unclassified. cover_shares da célula = área da classe dividida pela área de referência (soma 1, tolerância 1e-6); classes com área zero ficam fora. A dominante é a classe com maior área; empate em área (diferença menor que 1e-9 m2) resolvido pelo menor rótulo alfabético."
    on_violation: Não se aplica.
    source: FR4.4, FR4.5, FR4.7, FR4.8, AC5.1.2, AC5.1.3
  - id: BR7.5
    statement: Ilhas são grupos conexos de células quentes a distância 1.
    category: calculation
    applies_to: HeatIslandDetector
    trigger: Células quentes marcadas.
    logic: "Grafo cujos nós são as células quentes e as arestas ligam células a distância 1 (h3.grid_disk(c, 1)). Cada componente conexo é uma ilha. Nenhum outro algoritmo de clustering é usado."
    on_violation: Não se aplica.
    source: FR5.4, FR5.7, AC5.1.4
  - id: BR7.6
    statement: Atributos de cada ilha.
    category: calculation
    applies_to: HeatIslandDetector
    trigger: Ilha formada.
    logic: "island_id = HI- mais o menor índice H3 lexicográfico do grupo. cell_count, area_km2 = soma de h3.cell_area(c, unit='km^2') arredondada a 6 casas, lst_mean = média dos lst_mean das células do grupo ponderada por valid_pixel_count, lst_max = maior lst_mean de célula do grupo, dominant_cover = classe com maior área somada nas células do grupo (mesmo desempate), cover_shares = área somada de cada classe nas células do grupo dividida pela soma das áreas de referência das células (área projetada de BR7.4, soma 1, tolerância 1e-6), centroid = (longitude, latitude) WGS84 do centroide da união dos polígonos das células, cell_indexes ordenados."
    on_violation: Não se aplica.
    source: FR5.6, FR5.8, AC5.1.4
  - id: BR7.7
    statement: Ranking determinístico.
    category: policy
    applies_to: HeatIslandDetector
    trigger: Ilhas formadas.
    logic: "Ordenar por area_km2 decrescente, depois lst_mean decrescente, depois island_id crescente; rank começa em 1."
    on_violation: Não se aplica.
    source: FR5.5, AC5.1.5
  - id: BR7.8
    statement: Resultado idêntico para a mesma entrada.
    category: constraint
    applies_to: HeatIslandDetector
    trigger: Duas execuções com mesmo LstRaster e LandCoverLayer.
    logic: "Sem aleatoriedade; células e ilhas ordenadas por índice; cálculo em precisão dupla; cells, islands, identificadores, ranking e dominant_cover idênticos."
    on_violation: Teste de determinismo falha.
    source: FR5.9, NFR1, AC5.1.6
  - id: BR7.9
    statement: Nenhuma célula quente resulta em zero ilhas, sem falha.
    category: policy
    applies_to: HeatIslandDetector
    trigger: Limiar confiável e nenhuma célula quente.
    logic: "status=no_islands_detected, islands vazia, cells preservada."
    on_violation: Não se aplica.
    source: FR9.1, AC5.1.7
  - id: BR7.10
    statement: Pré-condição e procedência.
    category: validation
    applies_to: HeatIslandDetector
    trigger: Chamada de detect.
    logic: "IF statistics_available falso THEN PipelineStageError(stage=heat-islands, category=internal), porque o PipelineCli não deve chamar detect sem pixel válido (C2). DetectionResult.data_origin é synthetic quando LstRaster.data_origin ou LandCoverLayer.data_origin é synthetic, e real só quando os dois são real (resultado sintético nunca aparece como real, ADR-011). Registrar ProvenanceEntry(local_computation) com resolução H3, limiar, contagens e as duas origens de entrada; quando divergem, a entrada registra divergent_origins verdadeiro e um aviso no log."
    on_violation: Código de saída 1.
    source: C2, NFR2, ADR-011
```

## Resumo das regras

| Regra | Tema |
|---|---|
| BR7.1 a BR7.3 | Agregação H3, limiar e limiar não confiável |
| BR7.4 | Cobertura dominante por célula |
| BR7.5 a BR7.9 | Grupos, atributos, ranking, determinismo e nenhuma ilha |
| BR7.10 | Pré-condição, procedência e origem dos dados |
