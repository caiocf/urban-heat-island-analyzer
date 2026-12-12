# Entidades — U1 `u1-skeleton-lst` (Walking skeleton e LST)

## Sources

- `unit-of-work.md` (U1) e `unit-of-work-story-map.md` (US1.1, US2.1, US3.1 e a parte base de US9.1).
- `components.md` (entidades dos componentes `AreaOfInterest`, `LandsatSceneSelector`, `LstCalculator`, `OutputWriter` e `RunContext`) e `contract-summary.md` (tipos de fronteira de U1, contratos C1, C2, C8, C9, C10 e C11).
- `requirements.md` (FR1 a FR3, FR9.3, FR9.4, FR9.6, NFR1 a NFR8) e `stories.md` (critérios AC1.1.x, AC2.1.x, AC3.1.x e AC9.1.x).
- Os nomes, donos e atributos de fronteira são os aprovados em Contract Design. Nada de entidade nova foi criada, exceto o valor interno `CalibrationCoefficients` (não atravessa fronteira) e o valor `skeleton_completed` de `ExecutionOutcome.detail_status` (adição aprovada e espelhada em `contract-summary.md`, ver `functional-spec.md`).

## Modelo de entidades

```yaml
entities:
  - name: AreaDefinition
    owner: AreaOfInterest
    description: Área de interesse validada. Imutável depois de criada.
    attributes:
      area_id: "str; obrigatório; único; hash determinístico (SHA-256, 12 primeiros hex) da geometria normalizada"
      geometry: "GeoJSON Polygon ou MultiPolygon, WGS84, longitude e latitude; obrigatório; válido e não vazio"
      bbox: "tuple[float, float, float, float]; obrigatório; oeste, sul, leste, norte; oeste < leste e sul < norte"
      origin: "Literal default | cli_bbox | cli_geojson | config; obrigatório"
    constraints:
      - "longitude entre -180 e 180, latitude entre -90 e 90, todos os valores finitos"
      - "geometria que cruza o antimeridiano é rejeitada (oeste maior ou igual a leste)"
    relationships: []

  - name: DateWindow
    owner: AreaOfInterest (tipo de fronteira de U1)
    description: Intervalo fechado de datas UTC, com os dois extremos incluídos.
    attributes:
      start: "date; obrigatório"
      end: "date; obrigatório; end maior ou igual a start"
    relationships: []

  - name: SceneSelection
    owner: LandsatSceneSelector
    description: Cena Landsat 8 ou 9 de nível 1 escolhida, com as janelas de busca e os endereços dos ativos.
    attributes:
      scene_id: "str; obrigatório; único no catálogo"
      platform: "Literal LANDSAT_8 | LANDSAT_9; obrigatório"
      collection: "str; obrigatório; igual a landsat-c2l1 nesta versão"
      provider: "str; obrigatório"
      acquired_at: "datetime UTC; obrigatório"
      cloud_cover: "float percentual; obrigatório; estritamente menor que 20"
      reference_date: "date; obrigatório"
      initial_window: "DateWindow; obrigatório; 16 dias"
      fallback_window: "DateWindow; obrigatório; 30 dias"
      selected_window: "Literal initial | fallback; obrigatório"
      asset_hrefs: "Mapping[str, SensitiveUrl]; obrigatório; chaves lwir11, red, nir08, qa_pixel, mtl; endereço bruto só em memória; as chaves reais são confirmadas pela sonda de acesso real (BR3.12)"
      calibration_ref: "SensitiveUrl; obrigatório; endereço do MTL"
    relationships:
      - {target: AreaDefinition, cardinality: "N:1", direction: "SceneSelection referencia AreaDefinition.area_id"}

  - name: CalibrationCoefficients
    owner: LstCalculator
    description: Coeficientes lidos do MTL da cena. Valor interno de U1, nunca atravessa uma fronteira de Unit.
    attributes:
      radiance_mult_b10: "float; obrigatório"
      radiance_add_b10: "float; obrigatório"
      k1_constant_b10: "float; obrigatório; maior que 0"
      k2_constant_b10: "float; obrigatório; maior que 0"
      reflectance_mult_b4: "float; obrigatório"
      reflectance_add_b4: "float; obrigatório"
      reflectance_mult_b5: "float; obrigatório"
      reflectance_add_b5: "float; obrigatório"
      sun_elevation_deg: "float; obrigatório; maior que 0 e até 90"
    relationships:
      - {target: SceneSelection, cardinality: "1:1", direction: "extraído do MTL de SceneSelection.calibration_ref"}

  - name: LstRaster
    owner: LstCalculator
    description: Grade local de LST em graus Celsius, com a máscara aplicada, entregue por referência.
    attributes:
      lst_id: "str; obrigatório; único"
      pixel_grid_ref: "Path; obrigatório; raster georreferenciado local da execução, uma banda, valores float32"
      crs: "str; obrigatório; sistema projetado do raster de origem, por exemplo EPSG:32613"
      resolution: "tuple[float, float]; metros; ambos maiores que 0"
      unit: "Literal degC; obrigatório"
      nodata_value: "float; obrigatório; padrão -9999.0"
      valid_pixel_count: "int; obrigatório; maior ou igual a 0"
      statistics_available: "bool; obrigatório"
      lst_min: "float | None"
      lst_mean: "float | None"
      lst_max: "float | None"
      mask_summary: "Mapping[str, int]; obrigatório; chave valid mais uma chave por motivo de máscara (fill, dilated_cloud, cirrus, cloud, cloud_shadow, saturated, outside_aoi, radiance_invalid, ndvi_invalid, lst_invalid); a soma de todas as chaves é igual ao total de pixels da janela e valid é igual a valid_pixel_count"
      reference: "SceneSelection.scene_id"
    constraints:
      - "statistics_available falso implica valid_pixel_count igual a 0 e lst_min, lst_mean e lst_max iguais a None"
      - "nenhum valor de temperatura é preenchido, estimado ou simulado"
      - "lst_min menor ou igual a lst_mean menor ou igual a lst_max quando disponíveis"
      - "valid_pixel_count é a contagem de pixels sem nenhum motivo de máscara; mask_summary['valid'] é igual a ela"
    relationships:
      - {target: SceneSelection, cardinality: "N:1", direction: "LstRaster referencia SceneSelection.scene_id"}

  - name: ProvenanceEntry
    owner: RunContext
    description: Registro de uma fonte externa ou de um cálculo local. Sempre sanitizado.
    attributes:
      entry_id: "str; obrigatório; único na execução"
      step: "str; obrigatório; nome da etapa"
      source_kind: "Literal stac_catalog | landsat_asset | openstreetmap | embedding_model | embedding_database | configuration | local_computation"
      source_name: "str; obrigatório"
      reference: "str; obrigatório; sem query, fragmento nem credenciais"
      retrieved_at: "datetime UTC; obrigatório"
      details: "Mapping[str, str]; sanitizado"
    relationships:
      - {target: RunRecord, cardinality: "N:1", direction: "guardada em RunRecord.provenance_entries"}

  - name: DependencyStatus
    owner: RunContext
    description: Estado validado de uma dependência externa (servidor, cliente direto, credencial, conjunto de dados).
    attributes:
      dependency_name: "str; obrigatório"
      kind: "Literal mcp_server | direct_client | external_dataset | external_model | credential"
      available: "bool; obrigatório"
      validated_at: "datetime UTC | None; None enquanto não validada"
      detail: "str; sanitizado"
    relationships: []

  - name: TimeoutPolicy
    owner: RunContext
    description: Política de tempo limite das chamadas externas.
    attributes:
      call_timeout_seconds: "float; obrigatório; maior que 0; padrão 60"
    relationships: []

  - name: RetryPolicy
    owner: RunContext
    description: Política de tentativas com espera crescente e limitada.
    attributes:
      max_attempts: "int; obrigatório; maior ou igual a 1; padrão 3"
      initial_delay_seconds: "float; obrigatório; maior ou igual a 0; padrão 1.0"
      growth_factor: "float; obrigatório; maior ou igual a 1; padrão 2.0"
      max_delay_seconds: "float; obrigatório; maior ou igual a initial_delay_seconds; padrão 30.0"
    relationships: []

  - name: RunRecord
    owner: RunContext
    description: Registro da execução. O run_id nasce aqui e só aqui.
    attributes:
      run_id: "str; obrigatório; único; formato AAAAMMDDTHHMMSSZ-<8 hex>"
      effective_config: "Mapping[str, object]; sanitizada, sem segredos"
      timeout_policy: "TimeoutPolicy"
      retry_policy: "RetryPolicy"
      step_timings: "Mapping[str, float]; segundos por etapa, relógio monotônico"
      counts: "Mapping[str, int]"
      provenance_entries: "Sequence[ProvenanceEntry]"
      log_path: "Path; obrigatório"
    relationships:
      - {target: ProvenanceEntry, cardinality: "1:N", direction: "RunRecord contém ProvenanceEntry"}

  - name: ExecutionSummary
    owner: OutputWriter
    description: Resumo de execução do corte, gravado em Markdown.
    attributes:
      summary_id: "str; obrigatório; único"
      run_id: "str; referência a RunRecord.run_id"
      scene_id: "str | None"
      acquired_at: "datetime UTC | None"
      reference_date: "date; obrigatório"
      initial_window: "DateWindow; obrigatório"
      fallback_window: "DateWindow; obrigatório"
      cloud_cover: "float | None"
      valid_pixel_count: "int; obrigatório"
      statistics_available: "bool; obrigatório"
      lst_min: "float | None"
      lst_mean: "float | None"
      lst_max: "float | None"
      step_timings: "Mapping[str, float]"
      files: "Sequence[Path]"
      area_bbox: "tuple[float, float, float, float]; obrigatório; bbox da área em WGS84"
      selected_window: "Literal initial | fallback | None; None quando nenhuma cena foi escolhida"
      mask_summary: "Mapping[str, int] | None; None quando a LST não foi calculada; mesma regra de LstRaster.mask_summary"
      detail_status: "Literal skeleton_completed | no_valid_pixels | stage_error; obrigatório; copiado do ExecutionOutcome decidido pelo PipelineCli"
      failure_stage: "str | None; etapa que falhou, só com stage_error ou no_valid_pixels"
      failure_message: "str | None; mensagem sanitizada"
      timeout_policy: "TimeoutPolicy; efetiva"
      retry_policy: "RetryPolicy; efetiva"
      total_duration_seconds: "float; obrigatório; relógio monotônico"
      method_note: "str; obrigatório; nota fixa de limitações do cálculo (BR3.13)"
    constraints:
      - "statistics_available falso implica estatísticas None; o resumo marca como indisponível e nunca inventa valores"
    relationships:
      - {target: SceneSelection, cardinality: "N:1", direction: "referencia scene_id"}
      - {target: LstRaster, cardinality: "N:1", direction: "traz as estatísticas"}
      - {target: RunRecord, cardinality: "N:1", direction: "repete run_id"}

  - name: ExecutionOutcome
    owner: PipelineCli (tipo de fronteira de U1)
    description: Desfecho da execução, decidido só pelo PipelineCli e entregue pronto ao OutputWriter.
    attributes:
      category: "Literal success | stage_failure | invalid_usage_or_area | partial_similarity_incomplete"
      detail_status: "Literal skeleton_completed | islands_detected | no_islands_detected | threshold_unreliable | similarity_incomplete | no_valid_pixels | stage_error | invalid_input"
      similarity_status: "Literal complete | incomplete | not_applicable | None; None no corte de U1"
      stage: "str | None"
    constraints:
      - "no corte de U1 só ocorrem skeleton_completed, no_valid_pixels, stage_error e invalid_input"
    relationships: []

  - name: WriteResult
    owner: OutputWriter (tipo de fronteira de U1)
    description: Resultado da gravação de arquivos. Não decide código de saída.
    attributes:
      files: "Sequence[Path]; todos gravados de forma atômica"
      sections_written: "Sequence[str]"
      notes: "Sequence[str]; observações sem decisão de código de saída"
    relationships: []

  - name: PipelineStageError
    owner: RunContext (tipo de erro de U1)
    description: Falha de etapa com mensagem sanitizada e ação sugerida.
    attributes:
      stage: "str; obrigatório; nome da etapa"
      category: "Literal validation | source_unavailable | authentication | data_unavailable | internal"
      message: "str; obrigatório; sanitizada"
      detail: "Mapping[str, str]; sanitizado"
      remediation: "str; obrigatório; sem segredos"
    relationships: []
```

## Resumo

U1 define 14 entidades e tipos: 9 aprovados em Contract Design (`AreaDefinition`, `SceneSelection`, `LstRaster`, `ProvenanceEntry`, `DependencyStatus`, `RunRecord`, `ExecutionSummary`, `ExecutionOutcome`, `WriteResult`), `DateWindow`, as duas políticas (`TimeoutPolicy`, `RetryPolicy`), o tipo de erro `PipelineStageError` e o valor interno `CalibrationCoefficients`. Cada entidade tem um único componente dono, e os consumidores de Units posteriores importam, não duplicam.
