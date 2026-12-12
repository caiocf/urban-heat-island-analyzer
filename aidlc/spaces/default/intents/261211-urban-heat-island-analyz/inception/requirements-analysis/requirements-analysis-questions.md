# Perguntas de Análise de Requisitos — Urban Heat Island Analyzer

Descrição do projeto: Analisador de Ilhas de Calor Urbano que recupera dados térmicos do Landsat,
calcula a Temperatura da Superfície Terrestre (LST), sobrepõe com uso do solo do OpenStreetMap,
aplica clustering espacial para identificar ilhas de calor, gera um mapa de calor indexado por H3
e usa embeddings para encontrar padrões urbanos semelhantes globalmente.

---

## Q1. [Usuário / Analista Urbano] Área geográfica alvo e resolução

O analisador deve funcionar para qualquer cidade do mundo, ou há uma área geográfica padrão
para os primeiros testes? E qual é a resolução espacial aceitável para a LST?

A. Qualquer cidade do mundo (o usuário fornece as coordenadas / nome da cidade ao rodar o pipeline).
B. Uma cidade específica predefinida no código (configurável depois).
C. Múltiplas cidades em lote (o usuário fornece uma lista).
X. Other (please specify)

[Answer]: X

Follow the AWS Skill Builder GeoAI course requirements.

- Accept arbitrary bounding boxes as GeoJSON.
- Default area: Denver metropolitan area, Colorado, USA.
- Default bounding box: [-105.1, 39.6, -104.7, 39.9].
- Allow the user to configure a different area of interest.
- Preserve the source raster resolution and metadata during processing.
- Aggregate the final LST results to H3 resolution 9.

---

## Q2. [Cientista de Dados / Desenvolvedor] Fonte de dados Landsat e acesso à API

Qual fonte e método de acesso a dados do Landsat deve ser usado?

A. NASA EarthData / USGS EarthExplorer via API.
B. Google Earth Engine.
C. Microsoft Planetary Computer.
D. Arquivo local.
X. Other (please specify)

[Answer]: X

- Retrieve Landsat 8/9 Band 10 thermal data from STAC catalogs.
- Prefer using the geo-stac MCP server for data discovery.
- Select the most recent suitable scene with less than 20% cloud cover.
- Fall back to a 30-day search window if no cloud-free scene is available.
- Retrieve the spectral bands and metadata required for NDVI and LST calculation.
- Select a STAC provider that supplies the required thermal data and calibration coefficients.
- Validate data availability before implementation.

---

## Q3. [Cientista de Dados] Método de cálculo da LST

Qual algoritmo deve ser usado para calcular a Temperatura da Superfície Terrestre a partir das
bandas térmicas do Landsat?

A. Mono-window algorithm.
B. Split-window algorithm.
C. Single-channel algorithm.
D. Usar produto LST já processado.
X. Other (please specify)

[Answer]: A

Follow the LST calculation described in the AWS course:

- Convert Landsat Band 10 digital numbers (DN) to radiance and brightness temperature using the appropriate calibration coefficients.
- Calculate NDVI using the required spectral bands.
- Apply NDVI-based emissivity estimation and correction.
- Calculate Land Surface Temperature (LST).
- Express final temperature values in degrees Celsius.
- Mask invalid pixels, clouds and no-data values.
- Preserve metadata and data provenance.

Use input products compatible with this calculation and do not apply raw DN calibration to already processed LST products.

---

## Q4. [Analista Urbano / Cientista de Dados] Dados de uso do solo do OpenStreetMap

Como os dados de uso do solo do OSM devem ser usados na sobreposição com a LST?

A. Download via Overpass API.
B. Arquivo OSM local pré-baixado.
C. Rasters de uso do solo derivados do OSM.
D. Apenas categorias básicas de uso sem OSM detalhado.
X. Other (please specify)

[Answer]: A

- Retrieve OpenStreetMap land-use polygons for the area of interest.
- Retrieve building footprints for the area of interest.
- Prefer the geo-vector MCP server where applicable.
- Overlay land-use data with the thermal analysis.
- Classify each H3 cell by its dominant land cover type.
- Preserve the provenance of the source data.

---

## Q5. [Cientista de Dados] Algoritmo de clustering espacial

Qual algoritmo de clustering deve ser aplicado para identificar ilhas de calor?

A. DBSCAN.
B. K-Means sobre grades H3.
C. HDBSCAN.
D. Thresholding estatístico com média + 1,5 desvio padrão.
X. Other (please specify)

[Answer]: X

Follow the heat island detection method defined in the AWS course.

- Aggregate LST values into H3 resolution 9 cells.
- Calculate the mean and standard deviation of valid LST values.
- Identify hot cells where LST > mean + 2 standard deviations.
- Group spatially adjacent hot cells into heat island clusters.
- Rank clusters by geographic area and thermal intensity.
- Generate metadata for each detected cluster.

Do not introduce additional clustering algorithms unless technically required and approved.

---

## Q6. [Cientista de Dados / Analista Urbano] Resolução da grade H3 e saída do mapa de calor

Qual resolução da grade H3 de Uber deve ser usada para o mapa de calor indexado?

A. Resolução 7.
B. Resolução 8.
C. Resolução 9.
D. Resolução configurável pelo usuário.
X. Other (please specify)

[Answer]: C

- Use H3 resolution 9 as defined in the AWS course.
- Aggregate temperature values into H3 cells.
- Associate each cell with its dominant land cover type.
- Export the H3 heatmap as GeoJSON with temperature values.

---

## Q7. [Cientista de Dados] Embeddings e busca de padrões urbanos similares globalmente

Como os embeddings de padrões urbanos devem ser gerados e onde a busca por similaridade opera?

A. Embeddings de features agregadas por célula H3.
B. Embeddings de imagens de satélite usando ResNet ou ViT.
C. Embeddings de uma API externa de foundation model.
D. Comparação estatística direta sem modelo de embedding.
X. Other (please specify)

[Answer]: X

Follow the embedding search requirements defined in the AWS course.

- Use the Clay v1.5 geospatial foundation model.
- Generate embeddings for the top 5 detected heat islands.
- Prefer the geo-foundation-models MCP server for embedding operations.
- Search a compatible global geospatial embedding database for similar urban patterns.
- Prefer the geo-embedding-search MCP server for similarity search.
- Return the top 3 matches with geographic location and metadata.
- Preserve model version, embedding metadata and data provenance.
- Validate compatibility and availability of the global embedding dataset.

Do not replace Clay v1.5 with a generic language embedding model.

If the required model, data or MCP server is unavailable, document the limitation and request approval before implementing an alternative.

---

## Q8. [Desenvolvedor / Analista Urbano] Interface de saída e formato dos resultados

Como o usuário interage com o pipeline e quais são os formatos de saída esperados?

A. Linha de comando (CLI).
B. Notebook Jupyter.
C. Script Python com arquivo de configuração YAML/JSON.
D. API REST local.
X. Other (please specify)

[Answer]: X

Use a Python CLI as the initial interface to keep the project simple and reproducible.

Generate the outputs specified in the AWS course:

1. GeoJSON containing detected heat island polygons and metadata.
2. H3-indexed heatmap as GeoJSON, including temperature values.
3. Static heatmap visualization.
4. Summary report containing:
   - Detected heat islands.
   - Temperature statistics.
   - Geographic locations.
   - Land cover information.
   - Similar urban patterns.
   - Mitigation suggestions.

All results should be generated locally.

No cloud deployment or REST API is required for the initial implementation.

---