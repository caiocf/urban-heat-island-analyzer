# Regras de negócio — U4 `u4-similarity`

## Sources

- `requirements.md` (FR7.1 a FR7.10, FR9.6), `stories.md` (US7.1: AC7.1.1 a AC7.1.5) e `unit-of-work.md` (U4).
- `contract-summary.md` (C4, C6, C8, C11: `DatasetRef`, `IslandEmbedding`, `SimilarMatch`, `CompatibilityCheck`, `SimilarityResult`, `failed_dependency_values`) e `decisions.md` (ADR-007, ADR-010, ADR-011).
- Esquemas das ferramentas MCP `geo-foundation-models.embed_tile` e `geo-embedding-search.search_embeddings` vistos nesta sessão, sem chamada.

## Regras

```yaml
rules:
  - id: BR8.1
    statement: A similaridade só se aplica com ilhas detectadas, para até 5 ilhas.
    category: policy
    applies_to: SimilaritySearch
    trigger: Chamada de search.
    logic: "A assinatura é a de C4: search(islands, scene, context). IF islands vazia (DetectionResult sem ilhas: no_islands_detected ou threshold_unreliable) THEN status=not_applicable, reason=no_islands, embeddings e matches vazios, nenhuma chamada externa. ELSE selecionar as ilhas de rank 1 a 5 (ou todas, quando há menos de 5) e registrar em reason e na procedência quantas foram selecionadas."
    on_violation: Não se aplica.
    source: FR7.1, FR7.8, AC7.1.1
  - id: BR8.2
    statement: Validação do modelo antes de qualquer embedding.
    category: validation
    applies_to: SimilaritySearch
    trigger: Antes do primeiro embed_tile.
    logic: "Verificações atribuídas a clay_model: model_version (o identificador configurado [similarity] model, padrão clay-v1.5, é aceito pelo servidor e a resposta declara Clay v1.5); sensor_and_resolution (o servidor declara aceitar Landsat 8 e 9 Collection 2 Level-2 a 30 m; sem essa declaração a verificação falha, nunca é presumida); vector_dimension do modelo é registrada a partir da primeira resposta e comparada com [similarity] expected_dimension quando configurado. Qualquer falha encerra com status=incomplete, failed_dependency=clay_model e nenhum embedding. Falha de transporte do servidor (ToolError network, unavailable, upstream ou authentication, depois das tentativas) é failed_dependency=foundation_model_server."
    on_violation: SimilarityResult incomplete; nunca troca de modelo (FR7.7).
    source: FR7.2, FR7.6, FR7.7, AC7.1.1, AC7.1.4, AC7.1.5
  - id: BR8.3
    statement: Montagem do tile de cada ilha a partir da cena Landsat.
    category: calculation
    applies_to: SimilaritySearch
    trigger: Ilha selecionada.
    logic: "Janela quadrada de [similarity] tile_size pixels (padrão 256, máximo 1024) centrada no centroide da ilha, no grid da cena (SceneSelection.proj_transform); bandas de reflectância de superfície em [similarity] bands (padrão SR_B2, SR_B3, SR_B4, SR_B5, SR_B6, SR_B7), lidas por RasterReaderPort.read_window. Tile com width, height, bands, format GTiff, dtype float32, data intercalado por banda em ordem de linha, latlon (latitude, longitude) do centroide e acquired de SceneSelection.acquired_at. Janela fora da cena é recortada à cena; tile com menos de metade de pixels válidos marca a ilha incomplete com reason tile_insufficient_valid_pixels, sem embedding."
    on_violation: Ilha incomplete.
    source: FR7.1, FR7.6, AC7.1.1
  - id: BR8.4
    statement: Embedding genuíno por ilha.
    category: calculation
    applies_to: SimilaritySearch
    trigger: Tile montado e modelo validado.
    logic: "embed_tile(tile, model) pela porta de ferramentas com timeout e tentativas de U1. IslandEmbedding com embedding_id determinístico (EMB- mais island_id), model_version da resposta, dimensions igual ao comprimento do vetor, source_tile com scene_id e janela, acquired, vector_ref (chave em memória do vetor) e reference=island_id. Vetor vazio, com valor não finito ou de dimensão diferente da primeira resposta falha vector_dimension (clay_model). Nada é preenchido nem estimado."
    on_violation: SimilarityResult incomplete com failed_dependency clay_model.
    source: FR7.1, FR7.5, AC7.1.1, AC7.1.3
  - id: BR8.5
    statement: Validação da base global antes da busca.
    category: validation
    applies_to: SimilaritySearch
    trigger: Antes da primeira search_embeddings.
    logic: "A base é descrita em [similarity.database] (name, version_or_date, scope, metric, data_period, dimension), porque search_embeddings não informa esses dados. Verificações atribuídas a global_embedding_database: database_is_global só passa com scope global declarado; data_period passa quando o ano de aquisição da cena está no período declarado; vector_dimension passa quando a dimensão declarada é igual à do modelo; a base não está vazia (uma busca com k igual a 1 devolve pelo menos um resultado). DatasetRef registra a declaração e compatible_with_model. Qualquer falha dá status=incomplete, failed_dependency=global_embedding_database. Falha de transporte do servidor é embedding_search_server."
    on_violation: SimilarityResult incomplete; nenhuma busca é declarada global.
    source: FR7.3, FR7.6, FR7.10, AC7.1.4, AC7.1.5
  - id: BR8.6
    statement: As 3 melhores correspondências com a métrica da base.
    category: calculation
    applies_to: SimilaritySearch
    trigger: Embedding e base validados.
    logic: "search_embeddings(query=vetor, k=3). Cada resultado vira SimilarMatch com match_id (MATCH- mais embedding_id mais posição), rank 1 a 3, location (longitude, latitude) tirada dos metadados do resultado, similarity_score devolvida pela base, metric e dataset da base declarada e metadata com os demais campos em texto sanitizado. Resultado sem localização válida é descartado e contado. Menos de 3 resultados: registrar quantos vieram (per_island_count na procedência). Nenhuma métrica própria é calculada."
    on_violation: Não se aplica.
    source: FR7.3, FR7.4, FR7.9, AC7.1.2, AC7.1.3
  - id: BR8.7
    statement: Classificação da falha e estado final.
    category: policy
    applies_to: SimilaritySearch
    trigger: Fim do processamento.
    logic: "A primeira falha na ordem foundation_model_server, clay_model, embedding_search_server, global_embedding_database define failed_dependency. per_island_status marca cada ilha selecionada complete ou incomplete. status=complete só com todas as verificações aprovadas, base global verificada e todas as ilhas complete; senão status=incomplete com reason. matches só traz ilhas complete. search não lança exceção por dependência indisponível; erro inesperado vira PipelineStageError(stage=similarity, category=internal)."
    on_violation: Código de saída 3 decidido por U5 (C6).
    source: FR7.7, AC7.1.5, ADR-010
  - id: BR8.8
    statement: Sem fabricação, sem troca de modelo e sem consulta por localização como busca global.
    category: constraint
    applies_to: SimilaritySearch
    trigger: Sempre.
    logic: "embeddings e matches só vêm das respostas das ferramentas. lookup_embeddings nunca é usada como busca de similaridade. Nenhum outro modelo de embeddings é tentado. Nenhum valor ausente é preenchido."
    on_violation: Teste de contrato falha.
    source: FR7.7, FR7.10, FR9.6, ADR-007
  - id: BR8.9
    statement: Procedência e registro.
    category: constraint
    applies_to: SimilaritySearch
    trigger: Cada chamada e o resultado.
    logic: "ProvenanceEntry(embedding_model) com servidor, modelo, versão e dimensão; ProvenanceEntry(embedding_database) com name, version_or_date, scope, metric e as verificações. validation lista as cinco CompatibilityCheck com detail. Contagens de ilhas selecionadas, embeddings, correspondências e descartes em RunContext.record.counts. Endereços e tokens passam pela redação de U1."
    on_violation: Não se aplica.
    source: FR7.5, AC7.1.3
  - id: BR8.10
    statement: Modo de demonstração sintética rotulado e nunca completo.
    category: policy
    applies_to: SimilaritySearch
    trigger: Execução com --demo-synthetic.
    logic: "Fontes sintéticas determinísticas de embedding e de busca, rotuladas SINTÉTICO, NÃO É OBSERVAÇÃO DE SATÉLITE, com model_version SYNTHETIC-DEMO, DatasetRef name SYNTHETIC-DEMO e scope unknown. Como a base não é global verificada, status=incomplete, failed_dependency=global_embedding_database e reason demo_synthetic. Na execução real, uma porta sintética é recusada (PipelineStageError, configuration)."
    on_violation: Código de saída 1 quando porta sintética aparece na execução real.
    source: ADR-011, FR9.6
```

## Resumo das regras

| Regra | Tema |
|---|---|
| BR8.1 | Aplicabilidade e seleção das 5 maiores ilhas |
| BR8.2 a BR8.4 | Validação do modelo, tile e embedding |
| BR8.5 e BR8.6 | Validação da base e as 3 melhores correspondências |
| BR8.7 e BR8.8 | Estado final, classificação da falha e proibição de fabricação |
| BR8.9 e BR8.10 | Procedência e modo sintético |
