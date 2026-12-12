# Resumo de Contratos — Urban Heat Island Analyzer

## Sources

- [Q1] O Unit provedor é dono dos tipos que expõe, conforme a posse de entidades de `components.md`. Os consumidores os importam. Anotações de tipo explícitas, sem ciclos, sem entidades duplicadas e sem abstrações compartilhadas desnecessárias.
- [Q2] Resultados esperados em objetos de resultado com estado explícito (completa, incompleta com motivo, não aplicável). Falhas inesperadas viram exceção que nomeia a etapa e dá informação acionável. Nenhuma credencial, token ou configuração sensível aparece em exceções, logs ou relatórios.
- [Q3] Quatro categorias públicas de saída da CLI (sucesso, falha de etapa, uso ou área inválidos, execução parcial). Sucesso usa o código zero, e as demais usam códigos documentados diferentes de zero. O código parcial é distinguível da falha total. Os números restantes são definidos em Functional Design.
- [Q4] Sem campo `schema_version` nesta implementação inicial. Os formatos de saída são documentados no README e validados por testes automatizados.
- [feedback] Decisões da pessoa ao aprovar condicionalmente este estágio: o `PipelineCli` é o único dono das decisões de código de saída e o `OutputWriter` só gera artefatos; categorias de desfecho explícitas; sanitização estendida de segredos; conformidade com a RFC 7946; propriedade do NDVI em U1; tipos de fronteira alinhados a `components.md`.
- Unidades e dependências de `unit-of-work.md` e `unit-of-work-dependency.md`, componentes e entidades de `components.md`, requisitos de `requirements.md`, decisões ADR-001 a ADR-010 e a matriz de ferramentas MCP de `design.md`.

## Princípios

A aplicação é um único pacote Python modular, executado por uma CLI local. As fronteiras entre Units são interfaces Python em processo. Não há REST, serviços implantados separadamente nem infraestrutura nova. Os contratos abaixo fixam o que atravessa cada fronteira, em que forma e o que acontece em falha, sem acrescentar funcionalidade. Os nomes finais de opções, arquivos e valores numéricos marcados como "Functional Design" são definidos no estágio seguinte.

## Contratos

| # | Provider Unit | Consumer | Mechanism | Owner |
|---|---|---|---|---|
| C1 | U1 | U2 | Interface Python em processo (shared-schema) | U1 |
| C2 | U1 | U3 | Interface Python em processo (shared-schema) | U1 |
| C3 | U2 | U3 | Interface Python em processo (shared-schema) | U2 |
| C4 | U3 | U4 | Interface Python em processo (shared-schema) | U3 |
| C5 | U3 | U5 | Interface Python em processo (shared-schema) | U3 |
| C6 | U4 | U5 | Interface Python em processo (shared-schema) | U4 |
| C7 | U2 | U5 | Interface Python em processo (chamada do PipelineCli completo) | U2 |
| C8 | U1 | U2, U3, U4, U5 | Interface Python em processo (RunContext e portas) | U1 |
| C9 | U1 (estendido por U5) | External: pessoa que usa a CLI | Linha de comando | U1 |
| C10 | U5 (os dois arquivos do corte: U1) | External: pessoa e programas que leem os arquivos | Arquivos GeoJSON, PNG e Markdown | U5 |
| C11 | U1, U2, U4 | External: servidores MCP e fontes externas | MCP por cliente próprio, com alternativas diretas configuráveis | U1, U2 e U4, por ferramenta |

## Tipos que atravessam as fronteiras (posse por Unit)

Cada tipo é definido pelo Unit dono e importado pelos consumidores. Os nomes e atributos das entidades seguem `components.md`. Tipos marcados como "tipo de fronteira" são invólucros de resultado ou de configuração que não são entidades de `components.md`: eles só agrupam entidades aprovadas e seu estado. Os campos marcados como "referência" são chaves que apontam para uma entidade aprovada de outro componente. As anotações são de tipo Python.

```yaml
shared-schema:
  owner: U1
  types:
    AreaDefinition:                      # entidade de AreaOfInterest
      area_id: str
      geometry: "GeoJSON Polygon ou MultiPolygon em WGS84, ordem longitude e latitude"
      bbox: "tuple[float, float, float, float]  # oeste, sul, leste, norte"
      origin: "Literal['default', 'cli_bbox', 'cli_geojson', 'config']"
    DateWindow:                          # tipo de fronteira
      start: date
      end: date
    SceneSelection:                      # entidade de LandsatSceneSelector
      scene_id: str
      platform: "Literal['LANDSAT_8', 'LANDSAT_9']"
      collection: str
      provider: str
      acquired_at: "datetime  # UTC"
      cloud_cover: "float  # percentual, estritamente menor que 20"
      reference_date: date
      initial_window: DateWindow
      fallback_window: DateWindow
      selected_window: "Literal['initial', 'fallback']"
      asset_hrefs: "Mapping[str, SensitiveUrl]  # lwir11, red, nir08, qa_pixel, mtl; endereços brutos só em memória"
      calibration_ref: "SensitiveUrl  # endereço do MTL; qualquer representação externa passa por sanitize_url"
      reference: "AreaDefinition.area_id"
    LstRaster:                           # entidade de LstCalculator
      lst_id: str
      pixel_grid_ref: "Path  # raster local da execução, em graus Celsius, com a máscara aplicada"
      crs: "str  # sistema projetado do raster de origem, por exemplo EPSG:32613"
      resolution: "tuple[float, float]  # metros"
      unit: "Literal['degC']"
      nodata_value: float
      valid_pixel_count: int
      statistics_available: bool
      lst_min: "float | None"
      lst_mean: "float | None"
      lst_max: "float | None"
      mask_summary: "Mapping[str, int]"
      reference: "SceneSelection.scene_id"
      invariants:
        - "statistics_available == False implica valid_pixel_count == 0 e lst_min, lst_mean, lst_max iguais a None"
        - "nenhum valor de temperatura é preenchido, estimado ou simulado"
        - "o NDVI é calculado dentro de LstCalculator (U1) e não atravessa esta fronteira"
    ProvenanceEntry:                     # tipo de fronteira, registrado em RunRecord.provenance_entries
      entry_id: str
      step: str
      source_kind: "Literal['stac_catalog', 'landsat_asset', 'openstreetmap', 'embedding_model', 'embedding_database', 'configuration', 'local_computation']"
      source_name: str
      reference: "str  # sempre sanitizada: sem query, sem fragmento, sem credenciais"
      retrieved_at: "datetime  # UTC"
      details: "Mapping[str, str]  # sanitizado"
    DependencyStatus:                    # entidade de RunContext
      dependency_name: str
      kind: "Literal['mcp_server', 'direct_client', 'external_dataset', 'external_model', 'credential']"
      available: bool
      validated_at: "datetime | None  # None enquanto não validada"
      detail: "str  # sanitizado"
    RunRecord:                           # entidade de RunContext; é guardada em RunContext.record
      run_id: "str  # única origem do identificador da execução"
      effective_config: "Mapping[str, object]  # sanitizada, sem segredos"
      timeout_policy: TimeoutPolicy
      retry_policy: RetryPolicy
      step_timings: "Mapping[str, float]  # segundos por etapa"
      counts: "Mapping[str, int]"
      provenance_entries: "Sequence[ProvenanceEntry]"
      log_path: Path
    ExecutionSummary:                    # entidade de OutputWriter, definida no corte de U1 e usada por U5
      summary_id: str
      run_id: "str  # repete RunRecord.run_id, referência"
      scene_id: "str | None  # referência a SceneSelection.scene_id"
      acquired_at: "datetime | None"
      reference_date: date
      initial_window: DateWindow
      fallback_window: DateWindow
      cloud_cover: "float | None"
      valid_pixel_count: int
      statistics_available: bool
      lst_min: "float | None"
      lst_mean: "float | None"
      lst_max: "float | None"
      step_timings: "Mapping[str, float]"
      files: "Sequence[Path]"
      invariants:
        - "statistics_available == False implica lst_min, lst_mean, lst_max iguais a None; o resumo marca as estatísticas como indisponíveis e nunca inventa valores"
    ExecutionOutcome:                    # tipo de fronteira, decidido só pelo PipelineCli e entregue ao OutputWriter
      category: "Literal['success', 'stage_failure', 'invalid_usage_or_area', 'partial_similarity_incomplete']"
      detail_status: "Literal['skeleton_completed', 'islands_detected', 'no_islands_detected', 'threshold_unreliable', 'similarity_incomplete', 'no_valid_pixels', 'stage_error', 'invalid_input']  # skeleton_completed: só o corte de U1 (adição aditiva de Functional Design de U1)"
      similarity_status: "Literal['complete', 'incomplete', 'not_applicable'] | None  # None quando a similaridade não chegou a ser avaliada (falha antes dela)"
      stage: "str | None"
      derivation: "um só detail_status por execução, com esta precedência: invalid_input, depois stage_error, depois no_valid_pixels, depois similarity_incomplete (só possível com ilhas detectadas), depois threshold_unreliable, depois no_islands_detected, e por fim islands_detected"
    WriteResult:                         # tipo de fronteira, devolvido pelo OutputWriter (usado no corte de U1 e nas saídas finais de U5)
      files: "Sequence[Path]"
      sections_written: "Sequence[str]"
      notes: "Sequence[str]  # observações para o relatório, sem decisão de código de saída"
  rule: "OutputWriter só gera artefatos (arquivos) e devolve WriteResult; ele recebe o ExecutionOutcome já decidido pelo PipelineCli e nunca decide, escolhe, recalcula nem sinaliza o código de saída da CLI"
  boundaries:
    outputwriter_skeleton:
      call: "OutputWriter.write_skeleton(lst: LstRaster, scene: SceneSelection | None, outcome: ExecutionOutcome, context: RunContext) -> WriteResult"
    C1:
      call: "LandCoverProvider.load(area: AreaDefinition, target_crs: str, context: RunContext) -> LandCoverLayer"
      note: "target_crs é LstRaster.crs, entregue pelo PipelineCli; U2 não lê os pixels da LST"
    C2:
      call: "HeatIslandDetector.detect(lst: LstRaster, land_cover: LandCoverLayer, context: RunContext) -> DetectionResult"
      note: "U3 lê a grade pelo LstRaster.pixel_grid_ref"
```

```yaml
shared-schema:
  owner: U2
  types:
    LandCoverLayer:                      # entidade de LandCoverProvider
      layer_id: str
      land_use_polygons: "FeatureCollection  # no sistema de coordenadas de target_crs"
      building_footprints: "FeatureCollection  # no sistema de coordenadas de target_crs"
      query: "Mapping[str, str]  # servidor ou Overpass, camadas, partes; sem credenciais"
      extracted_at: "datetime  # UTC"
      tile_log: "Sequence[TileRecord]"
      completeness_status: "Literal['complete']  # único valor produzido; uma camada incompleta nunca é devolvida"
      source_notes: "Sequence[str]"
      reference: "AreaDefinition.area_id"
    TileRecord:                          # tipo de fronteira, item de tile_log
      tile_id: str
      layer: str
      feature_count: int
      status: "Literal['complete', 'subdivided']  # uma parte 'failed' nunca aparece em uma camada devolvida"
  invariants:
    - "completeness_status só assume 'complete': LandCoverProvider.load devolve a camada apenas quando todas as partes foram recuperadas; qualquer parte não recuperável lança PipelineStageError e o tile_log da falha vai em detail"
    - "o atributo completeness_status é mantido porque components.md o lista, e registra a regra aprovada de completude (ADR-004) no valor devolvido"
    - "nunca devolve dados truncados em silêncio; o limite de feições do servidor não é aumentado para esconder um corte"
```

```yaml
shared-schema:
  owner: U3
  types:
    HeatCell:                            # entidade de HeatIslandDetector
      h3_index: "str  # resolução 9"
      lst_mean: "float  # graus Celsius"
      valid_pixel_count: int
      dominant_cover: "str  # inclui 'unclassified' e 'building'"
      is_hot: bool
      reference: "LstRaster.lst_id e LandCoverLayer.layer_id"
    HeatIsland:                          # entidade de HeatIslandDetector
      island_id: "str  # HI-<menor índice H3 lexicográfico do grupo>"
      rank: int
      cell_count: int
      area_km2: "float  # arredondada a 6 casas"
      lst_mean: float
      lst_max: float
      dominant_cover: str
      centroid: "tuple[float, float]  # longitude e latitude WGS84"
      cell_indexes: "Sequence[str]"
    DetectionResult:                     # tipo de fronteira
      cells: "Sequence[HeatCell]"
      islands: "Sequence[HeatIsland]  # já ordenadas pelo ranking aprovado"
      status: "Literal['islands_detected', 'no_islands_detected', 'threshold_unreliable']"
      status_reason: "Literal['insufficient_valid_h3_cells', 'zero_standard_deviation'] | None  # só com threshold_unreliable"
      valid_cell_count: int
      excluded_cell_count: int
      mean_lst: "float | None"
      std_lst: "float | None"
  invariants:
    - "pré-condição: LstRaster.statistics_available é verdadeiro; o PipelineCli não chama detect sem pixel válido (ver C2)"
    - "índices H3 usam coordenadas WGS84 válidas (latitude e longitude); a conversão a partir do CRS projetado ocorre antes da indexação"
    - "threshold_unreliable significa que há pixels válidos, mas menos de 30 células H3 válidas ou desvio padrão zero; é distinto de não haver nenhum pixel válido"
    - "islands vem vazia quando status é 'no_islands_detected' ou 'threshold_unreliable', e cells continua preenchida"
    - "mesma cena e mesmos parâmetros produzem cells, islands, identificadores e ranking idênticos"
  boundaries:
    C4: "SimilaritySearch.search consome islands (as 5 primeiras segundo o ranking)"
    C5: "OutputWriter e MitigationAdvisor consomem cells e islands"
```

```yaml
shared-schema:
  owner: U4
  types:
    DatasetRef:                          # tipo de fronteira
      name: str
      version_or_date: str
      scope: "Literal['global', 'regional', 'unknown']"
      compatible_with_model: bool
      source: "str  # sanitizada"
    IslandEmbedding:                     # entidade de SimilaritySearch
      embedding_id: str
      model_version: str
      dimensions: int
      source_tile: str
      acquired: "datetime | None"
      vector_ref: str
      reference: "HeatIsland.island_id"
    SimilarMatch:                        # entidade de SimilaritySearch
      match_id: str
      rank: int
      location: "tuple[float, float]  # longitude e latitude WGS84"
      similarity_score: float
      metric: str
      dataset: str
      metadata: "Mapping[str, str]"
      reference: "IslandEmbedding.embedding_id"
    CompatibilityCheck:                  # tipo de fronteira
      name: "Literal['model_version', 'vector_dimension', 'sensor_and_resolution', 'data_period', 'database_is_global']"
      passed: bool
      detail: str
      attributed_to: "Literal['clay_model', 'global_embedding_database']"
    SimilarityResult:                    # tipo de fronteira
      status: "Literal['complete', 'incomplete', 'not_applicable']"
      reason: "str | None  # obrigatório quando status é 'incomplete' ou 'not_applicable'"
      failed_dependency: "Literal['foundation_model_server', 'clay_model', 'embedding_search_server', 'global_embedding_database'] | None  # só com status 'incomplete'"
      embeddings: "Sequence[IslandEmbedding]"
      matches: "Sequence[SimilarMatch]"
      metric: "str | None  # a definida pela base de embeddings"
      dataset: "DatasetRef | None"
      validation: "Sequence[CompatibilityCheck]"
      per_island_status: "Mapping[str, Literal['complete', 'incomplete']]"
  failed_dependency_values:
    foundation_model_server: "o servidor geo-foundation-models está inacessível, falha ou recusa a chamada depois das tentativas"
    clay_model: "o servidor responde, mas o Clay v1.5 não está registrado ou o tile não passa nas verificações do modelo (model_version, sensor_and_resolution)"
    embedding_search_server: "o servidor geo-embedding-search está inacessível, falha ou recusa a chamada depois das tentativas"
    global_embedding_database: "a busca funciona, mas não há base verificada como global e compatível (database_is_global, data_period, vector_dimension), ou a base armazenada está vazia"
    discriminator: "foundation_model_server e embedding_search_server são falhas de disponibilidade ou transporte, depois das tentativas (ToolError com categoria network, unavailable ou upstream, ou authentication); clay_model e global_embedding_database são falhas de conteúdo ou compatibilidade, com o servidor respondendo"
    order: "foundation_model_server, depois clay_model, depois embedding_search_server, depois global_embedding_database; a primeira falha nessa ordem define failed_dependency"
    rule: "as quatro categorias não se sobrepõem; cada CompatibilityCheck é atribuída a uma só (attributed_to). Quando qualquer ilha fica incompleta (per_island_status), SimilarityResult.status é 'incomplete', e matches só contém correspondências genuínas das ilhas que terminaram"
  boundaries:
    C4:
      call: "SimilaritySearch.search(islands: Sequence[HeatIsland], scene: SceneSelection, context: RunContext) -> SimilarityResult"
      note: "scene vem de U1 e serve para montar o tile de cada ilha; a montagem do tile é definida em Functional Design e depende da validação de OQ2"
    C6: "o PipelineCli consome SimilarityResult, decide a categoria de saída e passa o resultado ao OutputWriter para gerar o relatório; o OutputWriter não decide o código de saída"
  invariants:
    - "embeddings e matches só contêm resultados genuínos; nunca são fabricados, preenchidos com dados simulados ou obtidos de outro modelo (ADR-007, ADR-010)"
    - "status 'complete' exige as cinco verificações de compatibilidade aprovadas e uma base global verificada"
    - "uma consulta por localização (lookup_embeddings) nunca é registrada como busca global sem a verificação"
    - "SimilaritySearch.search não lança exceção por dependência de embeddings indisponível: devolve status 'incomplete' com motivo e dependência; exceção só para falha inesperada que nomeia a etapa"
```

```yaml
shared-schema:
  owner: U5
  types:
    RunReport:                           # entidade de OutputWriter
      report_id: str
      run_id: "str  # repete RunRecord.run_id, referência"
      files: "Sequence[Path]"
      sections: "Sequence[str]"
      similarity_status: "Literal['complete', 'incomplete', 'not_applicable']"
      generated_at: "datetime  # UTC"
    MitigationSuggestion:                # entidade de MitigationAdvisor
      suggestion_id: str
      land_cover_class: str
      area_share: "float  # participação em área da classe na ilha"
      suggestion_key: str
      evidence: "str  # cita a ilha, a classe e a participação em área; sem estimativa de redução de temperatura"
      reference: "HeatIsland.island_id"
  boundaries:
    outputwriter_final:
      call: "OutputWriter.write_final(detection: DetectionResult, similarity: SimilarityResult, suggestions: Sequence[MitigationSuggestion], outcome: ExecutionOutcome, context: RunContext) -> WriteResult"
      note: "definida em U5, que depende de U1, U3 e U4; o ExecutionOutcome vem do PipelineCli e vira o membro metadata.execution_status dos GeoJSON e a seção de estado do relatório"
    mitigation:
      call: "MitigationAdvisor.advise(islands: Sequence[HeatIsland]) -> Sequence[MitigationSuggestion]"
      note: "puro: sem arquivos e sem rede; sem informação de cobertura devolve a indicação de que não há base"
  note: "WriteResult e ExecutionOutcome são definidos no schema de U1, porque o OutputWriter do corte (U1) também os usa e U1 não importa tipos de Units posteriores"
```

## Contrato C1: U1 para U2

**O que atravessa:** `AreaDefinition` e o sistema de coordenadas de destino, que é `LstRaster.crs`. O `PipelineCli` entrega os dois a `LandCoverProvider.load`.
**Falha:** fonte indisponível ou parte não recuperável lança `PipelineStageError(stage='land-cover')` com mensagem acionável. Sem dados simulados.
**Verificação de testes:** teste de contrato com `AreaDefinition` válida e `target_crs` de exemplo, com resposta gravada da fonte. Para a ida e volta de CRS (propriedade 2 do plano), vale a função de reprojeção onde ela existir; a posse é decidida em Functional Design.

## Contrato C2: U1 para U3

**O que atravessa:** `LstRaster` com `pixel_grid_ref` (raster local de LST em graus Celsius, máscara aplicada). U3 lê a grade pela referência, e não recebe os pixels copiados no valor.
**Pré-condição e dois casos distintos:**
- **Nenhum pixel válido** (`LstRaster.statistics_available` falso, `valid_pixel_count` zero): o `PipelineCli` não chama `HeatIslandDetector.detect`. O desfecho é falha de etapa (`ExecutionOutcome.detail_status='no_valid_pixels'`), e as saídas possíveis são só o resumo de execução com as estatísticas indisponíveis. Nada de temperatura é preenchido.
- **Pixels válidos, mas poucas células H3** (menos de 30 células H3 válidas ou desvio padrão zero): `detect` roda e devolve `DetectionResult` com `status='threshold_unreliable'` e `status_reason` (`insufficient_valid_h3_cells` ou `zero_standard_deviation`). Isso é distinto de "nenhum pixel válido" e de "nenhuma ilha detectada".
**Verificação de testes:** teste de contrato com um raster pequeno determinístico gravado em teste, nos dois casos.

## Contrato C3: U2 para U3

**O que atravessa:** `LandCoverLayer`, já em `target_crs`, com `tile_log` e `completeness_status`.
**Falha:** U3 só recebe camadas completas. `completeness_status` assume apenas `complete`: uma camada com parte não recuperável nunca é devolvida, e U2 lança `PipelineStageError` com o `tile_log` da falha em `detail`. Nenhum consumidor precisa tratar uma camada incompleta.
**Verificação de testes:** polígonos e edificações fixos, incluindo célula sem polígono (`unclassified`) e sobreposição de edificação com uso do solo (`building`), e o caso de parte não recuperável que lança a exceção.

## Contrato C4: U3 para U4

**O que atravessa:** a sequência `HeatIsland` já ordenada. U4 usa as 5 primeiras e, havendo menos, apenas as existentes, informando o número.
**Falha:** sem ilhas, U4 devolve `SimilarityResult` com `status='not_applicable'` e o motivo.
**Verificação de testes:** ranking determinístico com empates de área e de LST média.

## Contrato C5: U3 para U5

**O que atravessa:** `HeatCell` e `HeatIsland`, que alimentam o GeoJSON das ilhas, o mapa de calor H3, o PNG e as sugestões de mitigação.
**Comportamento:** `DetectionResult.status` define o texto do relatório: ilhas detectadas, nenhuma ilha detectada, ou limiar não confiável (com o motivo). O mapa de calor H3 é preservado nos três casos.
**Verificação de testes:** os três estados de `DetectionResult` produzem o relatório esperado. A propriedade 1 do plano (ida e volta do índice H3) apoia a consistência dos índices dos `HeatCell`.

## Contrato C6: U4 para U5 (pelo PipelineCli)

**O que atravessa:** `SimilarityResult` com `status`, `reason` e `failed_dependency`. O `PipelineCli` o recebe de U4, decide a categoria de saída e o entrega ao `OutputWriter` para o relatório.
**Comportamento (ADR-010):**
- `complete`: o relatório lista, para cada ilha, as correspondências com localização, pontuação, métrica e base.
- `incomplete`: todas as saídas geoespaciais já geradas são preservadas, e o relatório marca a seção de padrões semelhantes como incompleta, com o motivo e a dependência (`failed_dependency`). O `PipelineCli` encerra com a categoria de execução parcial. O `OutputWriter` só grava os arquivos.
- `not_applicable`: o relatório declara que a similaridade não se aplica, sem tratar isso como falha.
**Falha:** nunca se fabricam embeddings nem correspondências. O sucesso da similaridade não é condição para gerar saídas geoespaciais válidas.
**Verificação de testes:** os três estados, com respostas gravadas, incluindo cada valor de `failed_dependency`.

## Contrato C7: U2 para U5

**O que atravessa:** a mesma interface de `LandCoverProvider.load` do contrato C1, chamada pelo `PipelineCli` completo de U5. O contrato de entrada e de erro é o mesmo de C1.
**Verificação de testes:** teste de integração do pipeline completo em U5 com `LandCoverProvider` real e fonte gravada.

## Contrato C8: U1 para U2, U3, U4 e U5

**O que atravessa:** o `RunContext` e as portas de ferramentas. O contexto é passado de forma explícita; não há estado global mutável.

```yaml
shared-schema:
  owner: U1
  RunContext:
    record: "RunRecord  # run_id é gerado aqui, ao criar o contexto"
    config: "Mapping[str, object]  # configuração efetiva, sem segredos"
    timeout_policy: "TimeoutPolicy"
    retry_policy: "RetryPolicy"
    tools: "ToolPort"
    raster: "RasterReaderPort"
    redaction: "RedactionPolicy"
    methods:
      - "step(name: str) -> ContextManager  # registra duração e contagens da etapa"
      - "record_provenance(entry: ProvenanceEntry) -> None"
      - "dependency_status(name: str) -> DependencyStatus"
      - "record_dependency_status(status: DependencyStatus) -> None"
  TimeoutPolicy:
    call_timeout_seconds: float
  RetryPolicy:
    max_attempts: int
    initial_delay_seconds: float
    growth_factor: float
    max_delay_seconds: float
  ToolPort:
    call: "call(server: str, tool: str, arguments: Mapping[str, object]) -> Mapping[str, object]"
    implementations: "cliente MCP próprio (preferido); clientes diretos de STAC e Overpass só por configuração (ADR-003, ADR-004)"
    errors: "ToolError com categoria em {'validation', 'network', 'authentication', 'upstream', 'unavailable'} e o nome do servidor e da ferramenta"
  RasterReaderPort:
    read_window: "read_window(asset_href: SensitiveUrl, window: Mapping[str, int | float], bands: Sequence[int]) -> ndarray"
    fetch_text: "fetch_text(asset_href: SensitiveUrl) -> str  # adição aditiva de Functional Design de U1: baixa o MTL com as mesmas credenciais, timeout e tentativas (ADR-008)"
    implementations: "geo-raster por MCP (preferido); leitura direta de GeoTIFF só por configuração explícita (ADR-008)"
  errors:
    PipelineStageError:
      stage: "str  # nome da etapa"
      category: "Literal['validation', 'source_unavailable', 'authentication', 'data_unavailable', 'internal']"
      message: "str  # já sanitizada"
      detail: "Mapping[str, str]  # já sanitizado"
      remediation: "str  # ação sugerida, sem segredos"
  RedactionPolicy:
    sensitive_value: "SensitiveValue: tipo que mascara o conteúdo em repr, str, formatação, serialização e log"
    sensitive_url: "SensitiveUrl: guarda o endereço bruto só em memória, para a leitura; qualquer representação externa usa sanitize_url"
    functions:
      - "sanitize_url(url: str) -> str  # mantém esquema, host e caminho; remove credenciais no endereço, a query inteira (inclusive URLs assinadas e parâmetros de token como X-Amz-Signature, sig, token, access_token, key) e o fragmento"
      - "redact_mapping(values: Mapping[str, object]) -> Mapping[str, object]  # mascara cabeçalhos e chaves sensíveis"
      - "redact_text(text: str) -> str  # mascara tokens e credenciais que aparecem em texto livre"
    sensitive_headers: "Authorization, Proxy-Authorization, Cookie, Set-Cookie, X-Api-Key e qualquer cabeçalho com token"
    scope: "toda exceção, mensagem de log, relatório, resumo de execução, metadados de arquivos de saída, RunRecord, ProvenanceEntry, DependencyStatus e artefato de auditoria da aplicação passam pela política; credenciais lidas do .env têm o tipo SensitiveValue"
```

**Falha:** chamadas externas respeitam a política de timeout e de tentativas, sem repetir efeitos colaterais. Esgotadas as tentativas, a falha vira `ToolError` e a etapa a converte em `PipelineStageError` que nomeia a etapa.
**Segredos:** nenhuma credencial, token de acesso, cabeçalho de autorização, URL assinada nem parâmetro de query sensível aparece em exceção, log, relatório, resumo, metadados de saída, procedência ou artefato de auditoria. Endereços de ativos (`SceneSelection.asset_hrefs`) viram `SensitiveUrl` e, quando precisam aparecer em registro, passam por `sanitize_url`.
**Verificação de testes:** teste de contrato do mascaramento de segredos (inclusive URL assinada, cabeçalho e token em texto livre, em exceção, log, relatório e metadados), da política de tentativas e dos tempos.

## Contrato C9: argumentos da CLI e categorias de código de saída

**Superfície pública:** uma única CLI Python com um ponto de entrada. Os nomes finais das opções são definidos em Functional Design. A forma é a seguinte.

| Entrada | Descrição | Origem |
|---|---|---|
| Área de interesse | Um bounding box ou um arquivo GeoJSON; sem informação, usa Denver `[-105.1, 39.6, -104.7, 39.9]` | FR1 |
| Data de referência | Opcional; padrão é a data de execução em UTC | FR2.8 |
| Arquivo de configuração | Parâmetros de timeout e tentativas, alternativas diretas e caminhos | FR9.4, ADR-003 |
| Diretório de saída | Onde gravar as saídas | FR8 |

**Dono das decisões de código de saída:** o `PipelineCli` é o único dono. Ele decide a categoria (`ExecutionOutcome`) a partir do estado devolvido por cada etapa, com um só `detail_status` por execução e a precedência definida em `ExecutionOutcome.derivation`, e entrega o `ExecutionOutcome` pronto ao `OutputWriter` (`write_skeleton` e `write_final`). O `OutputWriter` só gera artefatos e devolve `WriteResult`, sem recalcular o desfecho; nenhuma outra etapa decide, escolhe ou sinaliza código de saída.

**Categorias de código de saída (Q3):** sucesso usa o código zero. As demais usam códigos documentados diferentes de zero, e o de execução parcial é distinto do de falha total. Os números exatos são definidos em Functional Design, conforme o ADR-010, documentados no `--help` e no README e cobertos por teste.

**Categorias de desfecho, decididas pelo `PipelineCli`:**

O estado da detecção (`detail_status`) e o estado da similaridade (`similarity_status`) são campos separados do `ExecutionOutcome`; "similaridade não se aplica" é um valor de `similarity_status` e não uma segunda situação.

| Situação | Categoria | `detail_status` | `similarity_status` | Saídas geradas |
|---|---|---|---|---|
| Ilhas detectadas e similaridade completa | Sucesso | `islands_detected` | `complete` | Todas |
| Nenhuma ilha detectada | Sucesso | `no_islands_detected` | `not_applicable` | GeoJSON das ilhas vazio e válido, mapa de calor H3, PNG e relatório declarando que nada foi detectado; sugestões e similaridade não se aplicam |
| Limiar não confiável: pixels válidos, mas menos de 30 células H3 válidas ou desvio padrão zero | Sucesso, com o estado registrado | `threshold_unreliable` | `not_applicable` | GeoJSON das ilhas vazio e válido, mapa de calor H3, PNG e relatório com o motivo; sugestões e similaridade não se aplicam |
| Ilhas detectadas e similaridade incompleta por dependência de embeddings indisponível | Execução parcial | `similarity_incomplete` | `incomplete` | Todas as saídas geoespaciais preservadas e o relatório com a seção marcada como incompleta, o motivo e a dependência |
| Nenhum pixel válido (corte ou pipeline completo) | Falha de etapa | `no_valid_pixels` | `None` | Só o resumo de execução, com as estatísticas indisponíveis e sem o PNG |
| Falha inesperada em uma etapa (fonte, autenticação, dados) | Falha de etapa | `stage_error` | `None` | O que já foi gerado com segurança e a mensagem que nomeia a etapa |
| Uso inválido da CLI ou área de interesse inválida | Uso ou área inválidos | `invalid_input` | `None` | Nenhuma; mensagem com o campo e o motivo |
| Corte de U1 concluído com pixels válidos (sem ilhas, H3 nem similaridade) | Sucesso | `skeleton_completed` | `None` | PNG de temperatura, resumo de execução e log (só U1) |

A categoria "Sucesso, com o estado registrado" para o limiar não confiável é o que `components.md` e os requisitos aprovados indicam (FR9.2: o mapa é preservado e o relatório informa o motivo, distinto de uma falha). O estado fica registrado no relatório e no membro `metadata` dos GeoJSON, e quem automatiza a CLI pode lê-lo ali. Se a pessoa preferir um código próprio para esse estado, isso é uma mudança de requisito.

## Contrato C10: arquivos de saída

Sem campo `schema_version` (Q4). Os formatos são documentados no README e validados por testes automatizados. Os nomes finais dos arquivos são definidos em Functional Design. O `OutputWriter` só gera estes artefatos e devolve `WriteResult`.

| Saída | Dono | Formato | Conteúdo mínimo |
|---|---|---|---|
| Polígonos das ilhas de calor | U5 | GeoJSON (RFC 7946) | `FeatureCollection` com um `Feature` por ilha (polígono e propriedades `island_id`, `rank`, `cell_count`, `area_km2`, `lst_mean`, `lst_max`, `dominant_cover`, `centroid`); sem ilhas, `features` vazio e válido |
| Mapa de calor H3 | U5 | GeoJSON (RFC 7946) | `FeatureCollection` com um `Feature` por célula H3 de resolução 9 (`h3_index`, `lst_mean` em graus Celsius, `valid_pixel_count`, `dominant_cover`, `is_hot`) |
| Visualização do mapa de calor | U5 | PNG estático | Mapa de calor com legenda e unidade em graus Celsius |
| Relatório-resumo | U5 | Markdown | Seções abaixo |
| PNG de temperatura do corte | U1 | PNG estático | Visualização da LST com legenda e unidade em graus Celsius |
| Resumo de execução do corte | U1 | Markdown | Campos de `ExecutionSummary`, abaixo |

**Conformidade com a RFC 7946 (GeoJSON):**
- as coordenadas estão em WGS84, na ordem longitude e latitude, com longitude entre -180 e 180 e latitude entre -90 e 90;
- não há membro `crs`;
- os polígonos têm anéis fechados (primeira e última posição iguais, ao menos quatro posições), com o anel exterior em sentido anti-horário e os anéis interiores em sentido horário (regra da mão direita);
- as geometrias são `Polygon` ou `MultiPolygon`, e nenhuma geometria atravessa o antimeridiano na área de interesse padrão;
- uma `FeatureCollection` vazia tem `features` igual a lista vazia e continua válida.
Os testes de contrato verificam a ordem das coordenadas e a orientação dos anéis dos polígonos gerados, inclusive os hexágonos H3 e os polígonos das ilhas.

**Membro `metadata`** (membro extra permitido pela RFC 7946) de cada `FeatureCollection`: `coordinate_reference_system` ("EPSG:4326"), `source_raster_crs`, `scene_id`, `acquired_at`, `reference_date`, janelas, `h3_resolution` (9), `temperature_unit` ("degC"), `run_id` e `execution_status` (o `detail_status` do `ExecutionOutcome` recebido do `PipelineCli`, sem ser recalculado) e `similarity_status`. Todos os valores sanitizados.

**Relatório (seções):** resumo da execução e estado (completa, parcial, sem ilhas ou com limiar não confiável); área de interesse; cena, data de referência e as duas janelas (e qual forneceu a cena); estatísticas de temperatura; ilhas de calor com localização e cobertura do solo; padrões urbanos semelhantes com o estado da similaridade (completa, incompleta com motivo e dependência, ou não aplicável), a métrica, a base e a versão do modelo; sugestões de mitigação (ao menos uma por ilha, citando ilha, classe e participação em área, sem afirmar redução de temperatura); procedência dos dados (cena e consulta do OpenStreetMap, com a completude das partes); tempos por etapa e total; política de timeout e tentativas efetiva; e as limitações e as dependências indisponíveis.

**Resumo de execução do corte:** os campos de `ExecutionSummary` (cena, data de aquisição, data de referência, janelas, cobertura de nuvens, pixels válidos, `statistics_available`, LST mínima, média e máxima em graus Celsius ou "indisponível", tempos por etapa e `run_id`). Sem pixel válido: o resumo é gravado com as estatísticas indisponíveis, o PNG não é gerado, e o `PipelineCli` encerra com a categoria de falha de etapa.

**Falha:** as saídas são gravadas de forma atômica; nunca fica arquivo parcial. Nenhum segredo vai para arquivos de saída.

## Contrato C11: servidores MCP e fontes externas

A matriz completa, com entradas, saídas e diferenças em relação ao curso, está em `design.md`. Este contrato fixa quem chama o quê e o que acontece em falha. A disponibilidade do Clay v1.5 e de uma base global de embeddings compatível não está validada e não é afirmada.

| Unit | Servidor e ferramenta usados em execução | Alternativa configurável | Falha |
|---|---|---|---|
| U1 | `geo-stac`: `stac_search_multi`, `list_collections` | Cliente STAC direto | `PipelineStageError` na etapa de cena, com área, datas e limite (FR2.7) |
| U1 | `geo-raster`: `read_window` | Leitura direta de GeoTIFF com credenciais do `.env` (ADR-008) | `PipelineStageError` na etapa de LST; sem dados simulados |
| U2 | `geo-vector`: `vector_features`, em partes e por camada (ADR-004) | Overpass API direta | `PipelineStageError` na etapa de uso do solo; nenhum truncamento silencioso |
| U4 | `geo-foundation-models`: `embed_tile` | nenhuma (Clay v1.5 é obrigatório) | `SimilarityResult` com `status='incomplete'` e `failed_dependency` (`foundation_model_server` ou `clay_model`) |
| U4 | `geo-embedding-search`: `search_embeddings` | nenhuma | `SimilarityResult` com `status='incomplete'` e `failed_dependency` (`embedding_search_server` ou `global_embedding_database`) |

Conferências em desenvolvimento, fora do caminho de execução: `geo-index` `index_cell` por amostra, `geo-ops`, `geo-query` e `lookup_embeddings` (ADR-009, `design.md`). Credenciais, URLs assinadas e cabeçalhos de todas essas chamadas seguem a política de sanitização do contrato C8.

## Regras de posse dos contratos

- O Unit provedor é dono de cada contrato e dos tipos que ele expõe [Q1]. Os consumidores importam, e não duplicam, esses tipos.
- O `PipelineCli` é o único dono das decisões de código de saída. O `OutputWriter` só gera artefatos.
- Uma mudança que quebra um contrato é feita na mesma alteração do provedor e dos consumidores, com teste de contrato atualizado, e é registrada em `decisions.md` quando altera uma decisão aprovada. Não há versionamento por campo (Q4).
- Mudanças aditivas ficam seguras porque os consumidores ignoram campos desconhecidos nos arquivos de saída e em `Mapping`.
- Os contratos seguem o grafo de Units: cada consumidor só importa tipos de Units anteriores.
- Todo contrato é coberto por teste automatizado (pytest, e Hypothesis nas propriedades do plano aprovado), sem rede, com respostas gravadas. Testes baseados em propriedades não substituem os testes de integração com dependências reais. A cobertura mínima de linhas em `src/` continua em 80%.

## Validação dos contratos

### Contra o grafo de dependências

| Contrato | Aresta do grafo | Verificação |
|---|---|---|
| C1 | U2 depende de U1 | Consistente |
| C2 | U3 depende de U1 | Consistente |
| C3 | U3 depende de U2 | Consistente |
| C4 | U4 depende de U3 (e usa `SceneSelection` de U1, e U4 depende de U1) | Consistente |
| C5 | U5 depende de U3 | Consistente |
| C6 | U5 depende de U4 | Consistente |
| C7 | U5 depende de U2 (aresta direta declarada) | Consistente |
| C8 | U2, U3, U4 e U5 dependem de U1 | Consistente |
| C9, C10 e C11 | Fronteiras externas; não criam aresta entre Units | Consistente |

Nenhum contrato exige que um Unit importe tipos de um Unit posterior, e não há ciclo.

### Contra `components.md`

Cada entidade de fronteira usa o nome, o dono e os atributos de `components.md` (`AreaDefinition`, `SceneSelection`, `LstRaster` com `pixel_grid_ref`, `LandCoverLayer` com `tile_log` e `completeness_status`, `HeatCell`, `HeatIsland`, `IslandEmbedding`, `SimilarMatch`, `ExecutionSummary`, `RunReport`, `RunRecord`, `DependencyStatus`, `MitigationSuggestion`). Os campos `reference` correspondem às referências declaradas em `components.md` (por exemplo, `IslandEmbedding` referencia `HeatIsland`, e `SimilarMatch` referencia `IslandEmbedding`). Os tipos de fronteira (`DateWindow`, `ProvenanceEntry`, `DatasetRef`, `DetectionResult`, `SimilarityResult`, `CompatibilityCheck`, `TileRecord`, `WriteResult`, `ExecutionOutcome`, políticas e portas) são invólucros e não entidades novas, e não duplicam nenhuma entidade.

### Rastreabilidade

| Contrato | Requisitos | Histórias | Decisões |
|---|---|---|---|
| C1 | FR1, FR3.6, FR4 | US1.1, US4.1 | ADR-004, ADR-009 |
| C2 | FR3, FR5.1, FR9.2, FR9.5 | US3.1, US5.1 | ADR-002, ADR-009 |
| C3 | FR4.5, FR4.7, FR4.8, FR5 | US4.1, US5.1 | ADR-004 |
| C4 | FR5.5, FR7.1, FR7.8 | US5.1, US7.1 | ADR-007 |
| C5 | FR5, FR6, FR8, FR9.1, FR9.2 | US5.1, US6.1, US8.1 | ADR-009 |
| C6 | FR7, FR8.4, FR9.6 | US7.1, US8.1 | ADR-007, ADR-010 |
| C7 | FR4 | US4.1, US8.1 | ADR-004 |
| C8 | FR9.3, FR9.4, NFR1, NFR2, NFR3, NFR5, NFR7 | US9.1 | ADR-003, ADR-005, ADR-008 |
| C9 | FR1, FR8.1, FR8.5, FR9.1, FR9.2 | US1.1, US3.1, US8.1, US9.1 | ADR-010 |
| C10 | FR6, FR8, FR9.1, FR9.3, NFR6 | US3.1, US6.1, US8.1 | ADR-010 |
| C11 | FR2, FR4.1, FR4.3, FR7.2, FR9.6 | US2.1, US4.1, US7.1 | ADR-003, ADR-004, ADR-007, ADR-008, ADR-009 |

Os sete requisitos do curso permanecem cobertos: REQ-1 por C1 e C9, REQ-2 por C11, REQ-3 por C2, REQ-4 por C1, C3 e C7, REQ-5 por C2, C3, C5 e C10, REQ-6 por C4 e C6, REQ-7 por C5, C6 e C10.

**Propriedades de Hypothesis e as fronteiras:** as quatro propriedades do plano aprovado seguem em `unit-of-work.md`. O NDVI (propriedade 3) é calculado dentro de `LstCalculator` e seus testes pertencem a U1, e não a uma fronteira: ele não atravessa C2, que só entrega `LstRaster` a U3. A ida e volta do índice H3 (propriedade 1) é de U3 e apoia a consistência dos índices em C5. A ida e volta de CRS (propriedade 2) vale para toda função de transformação onde ela existir (U1, U2 e, se for o caso, U3), e apoia C1. As invariantes de classificação (propriedade 4, em forma de invariantes da classificação local) são de U3 e apoiam C3.

As tarefas T1 a T10 do curso seguem preservadas em `unit-of-work.md`.

## Open questions

| Contract | Question | Blocks |
|---|---|---|
| C11 (U1) | O acesso aos pixels Landsat de nível 1 com credenciais reais funciona pela leitura direta e por `geo-raster`? (OQ1, ADR-008) | U1, e portanto o walking skeleton |
| C11 (U2) | As contagens por camada e a estabilidade do `geo-vector` permitem as partes planejadas, ou a Overpass direta passa a ser a principal? (ADR-004) | U2 |
| C11 e C6 (U4) | O Clay v1.5 está registrado em `geo-foundation-models`, aceita o tile montado, e existe uma base global compatível em `geo-embedding-search`? (OQ2, ADR-007) | U4 |
| C4 (U4) | Como montar o tile de cada ilha a partir de `SceneSelection` e das bandas, compatível com o modelo? | U4 |
| C1, C3 (U1, U2, U3) | Qual componente é dono da conversão de coordenadas entre o CRS projetado e WGS84? | Functional Design de U1, U2 e U3 |
| C9 | Quais são os nomes finais das opções da CLI e os números dos códigos de saída? | Functional Design de U1 e U5 |
| C10 | Quais são os nomes finais dos arquivos e as dimensões do PNG? O formato do resumo do corte é Markdown (suposição deste contrato, sem formato adicional)? | Functional Design de U1 e U5 |
