# Design — Urban Heat Island Analyzer

Documento arquitetural complementar, no formato do curso "Kiro for GeoAI — Spec-Driven Geospatial Development" (AWS Skill Builder). Ele reúne o fluxo de dados completo e as matrizes de uso das ferramentas MCP. Não substitui `components.md`, `decisions.md` nem `traceability.json`, que continuam sendo a fonte de verdade dos componentes, das decisões e da rastreabilidade.

## Sources

- [course] A arquitetura original do curso, fornecida pela pessoa na sua mensagem (fluxo de dados e matriz de uso das ferramentas), transcrita abaixo sem alteração, como referência educacional. O fluxo não tem a etapa de `zonal_stats` e a matriz a tem no passo 4; foi mantido como fornecido. Não havia cópia do material do curso entre os arquivos do projeto, então a fidelidade da transcrição se apoia na mensagem da pessoa, que aprovou este documento no portão de Domain Design.
- [validation] Chamadas de leitura feitas pelo Kiro em tempo de desenvolvimento nos servidores MCP instalados, registradas em `components.md`.
- Requisitos aprovados em `requirements.md`, histórias em `stories.md`, componentes em `components.md` e decisões em `decisions.md`.

## O que ainda não está validado

Este documento não afirma que o modelo Clay v1.5 nem uma base global de embeddings compatível estão disponíveis. Nada disso foi validado. O servidor `geo-foundation-models` está instalado e responde, mas o identificador de modelo do Clay v1.5 em `embed_tile` não foi confirmado, e nenhuma base global de embeddings foi encontrada ou verificada. As ferramentas de embedding e de busca de similaridade desta arquitetura são a proposta, e cada uma só vale depois da validação de FR7.6 (ver ADR-007).

## Arquitetura

### Data Flow (curso original)

```
AOI Input
→ [geo-stac: stac_search] → Landsat thermal scene
→ [geo-vector: vector_query] → OSM land-use + buildings
→ [geo-raster: band_math] → Land Surface Temperature
→ [geo-ops: spatial_join] → LST + land cover overlay
→ [geo-index: index_cell] → H3 aggregation
→ [geo-query: spatial_sql] → Clustering (DBSCAN via DuckDB)
→ [geo-foundation-models: embed_tile] → Embeddings for hot spots
→ [geo-embedding-search: search_similar] → Global pattern matching
```

### MCP Tool Usage Matrix (curso original)

| Step | Server | Tool | Input | Output |
|---|---|---|---|---|
| 1 | geo-stac | stac_search | AOI bbox, landsat-c2-l2-st | Scene URLs |
| 2 | geo-vector | vector_query | AOI bbox, osm_tags=["landuse","building"] | GeoJSON features |
| 3 | geo-raster | band_math | Thermal band URL, calibration expression | LST raster |
| 4 | geo-raster | zonal_stats | LST raster, land-use zones | Stats per zone |
| 5 | geo-ops | spatial_join | LST + buildings | Enriched features |
| 6 | geo-index | index_cell | All points to H3 resolution 9 | H3 cells |
| 7 | geo-query | spatial_sql | H3 cells, DBSCAN clustering | Cluster labels |
| 8 | geo-foundation-models | embed_tile | Top-5 cluster tiles | 1024-dimensional vectors |
| 9 | geo-embedding-search | search_similar | Embedding vectors, k=3 | Similar locations |

### Fluxo de dados proposto (versão instalada)

```
Entrada da área de interesse (AreaOfInterest)
→ [geo-stac: stac_search_multi, list_collections] → cena Landsat 8/9 de nível 1 (LandsatSceneSelector)
→ [geo-vector: vector_features, em partes e por camada] → uso do solo e edificações (LandCoverProvider)
→ [geo-raster: read_window, ou leitura direta de GeoTIFF configurada] + cálculo local mono-window → LST (LstCalculator)
→ cálculo local: agregação H3 e classificação de cobertura por célula (HeatIslandDetector)   [conferência: geo-index index_cell]
→ cálculo local: grupos de células quentes adjacentes na grade H3 (HeatIslandDetector)        [geo-query não usado em execução]
→ [geo-foundation-models: embed_tile] → embeddings Clay v1.5 das 5 maiores ilhas (SimilaritySearch)   [pendente de validação]
→ [geo-embedding-search: search_embeddings] → 3 correspondências por ilha (SimilaritySearch)          [pendente de validação]
→ regras de mitigação (MitigationAdvisor) → saídas (OutputWriter)
```

A arquitetura é híbrida (ADR-009, aprovado): os servidores MCP cuidam das integrações externas, da descoberta de dados e das operações geoespaciais adequadas, e o processamento local em Python cuida dos cálculos em larga escala (pixels, agregação H3, classificação espacial e agrupamento por adjacência). As ferramentas MCP também servem em desenvolvimento para validar e conferir os resultados locais, e nunca para chamadas por pixel. As ferramentas marcadas como pendentes dependem da validação de OQ2. Se uma dependência de embeddings falhar, as saídas geoespaciais são preservadas, o relatório indica a similaridade como incompleta e o programa termina com o código de saída de execução parcial (ADR-010).

### Matriz de uso das ferramentas MCP (versão instalada do Geospatial Power Pack)

Diferenças de nome conhecidas: `vector_query` virou `vector_features`, `zonal_stats` virou `zonal_statistics` e `search_similar` virou `search_embeddings`.

| Etapa | Componente | Servidor | Ferramenta real | Entrada | Saída | Uso | Disponibilidade e limitações | Diferença para o curso |
|---|---|---|---|---|---|---|---|---|
| 1 Cena | LandsatSceneSelector | geo-stac | `stac_search_multi` (também `stac_search` e `list_collections`) | bbox da área, `datetime_range` (janela de 16 dias; fallback de 30), `collections`, `limit`, `dedupe` | Itens com id, data, nuvens, endereços dos ativos e MTL, mais a origem de cada resultado | Execução (preferido) e desenvolvimento | Validado: o catálogo USGS devolveu 3 cenas Landsat 9 para Denver em 30 dias. `stac_search` usa só o catálogo configurado; `stac_search_multi` consulta cinco catálogos. Os ativos USGS exigem autenticação (ver etapa 3) | O curso usa a coleção `landsat-c2-l2-st` (produto Level-2 de temperatura de superfície). Aqui a coleção é `landsat-c2l1` (DN de nível 1), exigida pelo mono-window aprovado em Q3 e FR3. Usar o produto Level-2 como no curso mudaria FR3 e FR3.8 e exige a sua aprovação |
| 2 Uso do solo | LandCoverProvider | geo-vector | `vector_features` | bbox, `layers`, `max_area_km2`, `max_features` | FeatureCollection de OpenStreetMap e Overture | Execução (preferido), com a alternativa direta Overpass configurável | Limite padrão de 2.000 feições e 2.500 km2. Uma caixa de 0,01 grau no centro de Denver devolveu 36.011 feições sem filtro, e a chamada com a camada `building` falhou na fonte `overpass-api.de`. A ferramenta mescla OSM e Overture, e restringir a OSM é um ponto a validar. ADR-004 | O curso usa `vector_query` com `osm_tags=["landuse","building"]`. Aqui não há `osm_tags`: o filtro é `layers`, e os nomes das camadas ainda precisam ser confirmados |
| 3 LST | LstCalculator | geo-raster | `read_window` (leitura), mais cálculo local. `band_math` é a ferramenta do curso | `asset_href`, `window` como mapeamento (janela de pixels ou geográfica), `bands` | Pixels da janela | Execução (leitura); cálculo local pelo ADR-009 (aprovado) | A leitura da banda 10 do USGS falhou ("asset is too small to be a valid TIFF"), sinal de acesso autenticado. `window` em lista de inteiros foi recusado. O formato de saída de `read_window` e de `band_math` não foi verificado. Alternativa aprovada: leitura direta de GeoTIFF com credenciais (ADR-008) | O curso calcula a LST com uma expressão de `band_math` sobre o produto de temperatura. Aqui o mono-window completo precisa de várias bandas, da emissividade por NDVI e do MTL, e não se sabe se uma única expressão de `band_math` o cobre |
| 4 Estatísticas por zona | não proposto | geo-raster | `zonal_statistics` (`zonal_band_math` também existe) | endereço do raster, zonas em GeoJSON inline, estatísticas, banda | Estatísticas por zona | Não proposto em execução | Zonas inline em GeoJSON aumentam o pedido. Não foi chamada | O curso calcula estatísticas por zona de uso do solo. Nenhum requisito aprovado pede isso: a cobertura é decidida por célula H3, pela maior área (FR4.5). Adicionar seria nova funcionalidade |
| 5 Junção espacial | HeatIslandDetector (classificação de cobertura) | geo-ops | `spatial_join` (também `overlay`) | `left` e `right` em GeoJSON inline, `predicate` | FeatureCollection enriquecida | Cálculo local em execução (ADR-009, aprovado); MCP em conferência e desenvolvimento | GeoJSON inline: o pedido cresce com o número de feições. Não foi chamada | O curso une a LST às edificações por `spatial_join`. Aqui a classificação por célula usa a maior área (FR4.5, FR4.7, FR4.8), com edificação contada uma só vez |
| 6 Células H3 | HeatIslandDetector | geo-index | `index_cell` | `lon`, `lat`, `scheme` ("h3"), `resolution` (9) | Identificador da célula | Conferência por amostragem e desenvolvimento; agregação em massa local (ADR-009, aprovado) | Validado: o centro de Denver na resolução 9 deu `89268cda80bffff`. Aceita um ponto por chamada | O curso converte todos os pontos com `index_cell`. Aqui seria milhões de chamadas |
| 7 Agrupamento | HeatIslandDetector | geo-query | `spatial_sql` | `query`, `engine`, `sources` | Linhas do resultado | Não usado em execução; uso opcional em desenvolvimento | Validado: o motor DuckDB responde e expõe `ST_ClusterDBSCAN` e `ST_ClusterKMeans`. Veja a seção sobre `geo-query` | O curso agrupa com DBSCAN via DuckDB. Aqui o agrupamento aprovado é por adjacência de células H3 (FR5.4) |
| 8 Embeddings | SimilaritySearch | geo-foundation-models | `embed_tile` (também `embed_asset`) | tile de até 1024 por 1024 pixels (largura, altura, bandas, formato, dados, latlon, data) e identificador do modelo | Vetor de embedding, com a procedência do modelo | Execução proposta, pendente de validação | Não foi chamada. O identificador do Clay v1.5 no registro do servidor não foi confirmado. Não se sabe se o modelo instalado aceita Landsat | O curso gera vetores de 1024 dimensões para os 5 maiores agrupamentos. Aqui é o mesmo, para as 5 maiores ilhas, condicionado à validação (FR7.6) |
| 9 Busca | SimilaritySearch | geo-embedding-search | `search_embeddings` (o curso usa `search_similar`) | vetor de consulta, `k` (1 a 1.000) | Itens armazenados em ordem decrescente de similaridade | Execução proposta, pendente de validação | Busca só no que está armazenado e devolve vazio sem nada armazenado. Não foi chamada. Nenhuma base global compatível foi verificada, então não se afirma busca global (ADR-007) | O curso chama `search_similar` com k=3. Aqui o nome é `search_embeddings`, com k=3 |

Ferramentas de apoio, fora das nove etapas do curso:

| Uso | Componente | Servidor | Ferramenta | Uso | Observação |
|---|---|---|---|---|---|
| Validar coleções e disponibilidade (FR2.6) | LandsatSceneSelector | geo-stac | `list_collections` | Execução e desenvolvimento | Validado nos catálogos USGS e Planetary Computer |
| Conferir períodos de embeddings publicados | SimilaritySearch | geo-foundation-models | `available_embedding_periods` | Validação em desenvolvimento | Validado: só `2024-06` e `2025-06` |
| Consultar embeddings Clay v1.5 publicados do Sentinel-2 por bbox | SimilaritySearch | geo-foundation-models | `lookup_embeddings` | Desenvolvimento | Por localização, até 50 registros por chamada. Não é busca de similaridade global (FR7.10). Não foi chamada |
| Reprojetar e validar geometrias pequenas | LandCoverProvider | geo-ops | `transform_crs`, `validate_geometry` | Desenvolvimento e conferência de amostras; em execução a reprojeção e a validação são locais (ADR-009) | Não foram chamadas |
| Gravar embeddings no armazenamento | não proposto | geo-embedding-search | `store_embedding` | Não proposto | Povoar a base global seria acrescentar funcionalidade que os requisitos não pedem (ADR-007) |

### Diagrama da arquitetura proposta

```mermaid
flowchart TD
  AOI["Area de interesse<br/>AreaOfInterest"]
  subgraph MCPRT["Servidores MCP no cliente MCP proprio da aplicacao"]
    STAC["geo-stac<br/>stac_search_multi"]
    VEC["geo-vector<br/>vector_features"]
    RAS["geo-raster<br/>read_window"]
    FM["geo-foundation-models<br/>embed_tile"]
    ES["geo-embedding-search<br/>search_embeddings"]
  end
  DIRECT["Leitura direta de GeoTIFF<br/>configurada, ADR-008"]
  subgraph LOCAL["Processamento local ADR-009 aprovado"]
    LST["LstCalculator<br/>mono-window"]
    HID["HeatIslandDetector<br/>H3 e adjacencia"]
  end
  SIM["SimilaritySearch<br/>pendente de validacao"]
  MIT["MitigationAdvisor"]
  OUT["OutputWriter<br/>GeoJSON, PNG, relatorio"]
  IDX["geo-index index_cell<br/>conferencia por amostra"]
  QRY["geo-query spatial_sql<br/>nao usado em execucao"]

  AOI --> SCENE["LandsatSceneSelector"]
  SCENE -->|"busca de cenas"| STAC
  SCENE --> LST
  LST -->|"janelas de pixels"| RAS
  LST -.->|"ativo autenticado"| DIRECT
  AOI --> LCP["LandCoverProvider"]
  LCP -->|"pedidos limitados por camada, ADR-004"| VEC
  LST --> HID
  LCP --> HID
  HID -.->|"amostras"| IDX
  HID -.->|"nao proposto"| QRY
  HID --> SIM
  SIM -->|"embeddings"| FM
  SIM -->|"k igual a 3"| ES
  HID --> MIT
  HID --> OUT
  SIM --> OUT
  MIT --> OUT
  LST --> OUT
```

<!-- Text fallback: a área de interesse alimenta LandsatSceneSelector e LandCoverProvider. LandsatSceneSelector usa geo-stac stac_search_multi e entrega a cena a LstCalculator, que lê as janelas de pixels por geo-raster read_window ou por leitura direta de GeoTIFF configurada e calcula a LST localmente. LandCoverProvider usa geo-vector vector_features em pedidos limitados por camada. HeatIslandDetector recebe a LST e o uso do solo, agrega em H3 e agrupa por adjacência localmente, com conferência por amostra em geo-index e sem uso de geo-query. SimilaritySearch usa geo-foundation-models embed_tile e geo-embedding-search search_embeddings, pendentes de validação. MitigationAdvisor recebe as ilhas. OutputWriter recebe a LST, as ilhas, as similaridades e as sugestões e grava as saídas. O PipelineCli, que orquestra tudo, e o RunContext não aparecem para simplificar. -->

O `PipelineCli` chama cada componente na ordem acima e o `RunContext` fornece a todos a porta de ferramentas, as tentativas e a procedência. Eles aparecem em `components.md`.

## Por que `geo-query` não está proposto para execução

O curso agrupa as células quentes com DBSCAN, executado como `spatial_sql` no motor DuckDB. Esta arquitetura não o usa em execução por estas razões:

1. **O método aprovado é outro.** Os requisitos aprovados (FR5.4 e Q5) definem uma ilha de calor como um grupo conexo de células H3 quentes de resolução 9, onde duas células são adjacentes quando estão a distância 1 na grade H3. FR5.7 não permite outro algoritmo de clustering sem a sua aprovação. O DBSCAN agrupa por distância e por número mínimo de vizinhos (parâmetros de raio e de pontos mínimos) e marca pontos como ruído. Ele pode juntar células não adjacentes ou deixar células quentes isoladas de fora, e por isso produz grupos diferentes dos aprovados.
2. **O agrupamento por adjacência é um passo determinístico e pequeno.** Ele cabe em código local, é testável com fixtures e dá o mesmo resultado em toda execução (FR5.9), sem depender de um motor SQL, de parâmetros de raio e de pontos mínimos nem de uma instalação do DuckDB na máquina da pessoa.
3. **A capacidade foi verificada.** O motor DuckDB do `geo-query` está configurado e responde, e expõe `ST_ClusterDBSCAN` e `ST_ClusterKMeans`. O problema não é a ferramenta estar indisponível.

Em desenvolvimento, `spatial_sql` pode servir para conferir as contagens e as agregações calculadas localmente, sem entrar no caminho de execução. Adotar o DBSCAN do curso exige a sua aprovação explícita e a mudança de FR5.4, FR5.7, das histórias US5.1 e dos critérios que citam a adjacência, além da definição do raio e dos pontos mínimos. Sem essa aprovação, o agrupamento por adjacência H3 permanece.

## Dependências técnicas ainda não resolvidas

| Item | Estado |
|---|---|
| OQ1: acesso aos pixels Landsat de nível 1 | A cena e as bandas existem no catálogo USGS. A leitura falhou sem credenciais. Leitura direta configurada aprovada (ADR-008) e ainda não validada com credenciais reais |
| OQ2: Clay v1.5 e base global de embeddings compatível | Não validados. `geo-embedding-search` e `geo-foundation-models` estão instalados, mas o identificador do Clay v1.5 e a existência de uma base global não foram confirmados |
| OQ5: entrega parcial e código de saída quando uma dependência de embeddings falha | Resolvido pelo ADR-010: saídas geoespaciais preservadas, similaridade indicada como incompleta, código de saída parcial documentado, nada fabricado. Os valores dos códigos são definidos em Functional Design |
| Estabilidade e contagens por camada do `geo-vector` | Sujeitas à validação real da fonte (ADR-004) |
| Cálculo em massa local em vez de MCP (ADR-009) | Aprovado |

Prioridade de validação: os pré-requisitos OQ1 (acesso aos pixels Landsat de nível 1, com credenciais reais) e a validação do ADR-004 (contagens e estabilidade do `geo-vector`) devem ser validados primeiro, nas etapas de construção das histórias US2.1, US3.1 e US4.1. OQ2 (Clay v1.5 e base global de embeddings) é validado antes de implementar US7.1. Cada validação é pré-requisito técnico explícito e não retira funcionalidade.

## Rastreabilidade para as histórias

| Etapa | Componente | História |
|---|---|---|
| Área, cena e LST | AreaOfInterest, LandsatSceneSelector, LstCalculator | US1.1, US2.1, US3.1 |
| Uso do solo | LandCoverProvider | US4.1 |
| H3 e ilhas | HeatIslandDetector | US5.1 |
| Mapa de calor e saídas | OutputWriter | US6.1, US8.1 |
| Embeddings e busca | SimilaritySearch | US7.1 |
| Sugestões | MitigationAdvisor | US8.1 |
| Execução e procedência | RunContext | US9.1 |
