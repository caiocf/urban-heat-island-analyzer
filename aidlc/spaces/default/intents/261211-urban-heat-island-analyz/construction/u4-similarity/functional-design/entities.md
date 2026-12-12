# Entidades — U4 `u4-similarity`

## Sources

- `contract-summary.md` (schema de U4: `DatasetRef`, `IslandEmbedding`, `SimilarMatch`, `CompatibilityCheck`, `SimilarityResult`; C4, C6, C11), `components.md` (`SimilaritySearch`), `unit-of-work.md` (U4) e `stories.md` (US7.1).
- Reutiliza de U1 `SceneSelection`, `RunContext`, `ToolPort`, `RasterReaderPort`, redação e procedência, e de U3 `HeatIsland`. `decisions.md`: ADR-007, ADR-010, ADR-011.

## Modelo de entidades

Os tipos de fronteira seguem o contrato aprovado sem mudança de campo. As únicas adições são aditivas e internas a U4.

```yaml
entities:
  - name: SimilaritySettings
    owner: SimilaritySearch
    attributes:
      model: "str; padrão clay-v1.5"
      expected_dimension: "int | None; conferida quando definida"
      tile_size: "int; padrão 256, de 32 a 1024"
      bands: "tuple[str, ...]; padrão SR_B2 a SR_B7"
      top_islands: "int; fixo 5 (FR7.1)"
      top_matches: "int; fixo 3 (FR7.4)"
      database: "DatabaseDeclaration | None; sem declaração a base não é verificada"
  - name: DatabaseDeclaration
    owner: SimilaritySearch
    attributes:
      name: "str"
      version_or_date: "str"
      scope: "Literal global | regional | unknown"
      metric: "str; a métrica do índice da base (FR7.9)"
      data_period: "tuple[int, int]; anos inicial e final"
      dimension: "int"
  - name: IslandEmbedding
    owner: SimilaritySearch
    attributes:
      embedding_id: "str; EMB-<island_id>"
      model_version: "str; da resposta do servidor"
      dimensions: "int; comprimento do vetor"
      source_tile: "str; scene_id e janela de pixels"
      acquired: "datetime | None"
      vector_ref: "str; chave do vetor guardado em memória"
      reference: "HeatIsland.island_id"
  - name: SimilarMatch
    owner: SimilaritySearch
    attributes:
      match_id: "str; MATCH-<embedding_id>-<posição>"
      rank: "int; 1 a 3"
      location: "tuple[float, float]; longitude, latitude WGS84"
      similarity_score: "float; devolvida pela base"
      metric: "str; a da base"
      dataset: "str; DatasetRef.name"
      metadata: "Mapping[str, str]; sanitizado"
      reference: "IslandEmbedding.embedding_id"
  - name: SimilarityResult
    owner: SimilaritySearch (tipo de fronteira)
    attributes:
      status: "Literal complete | incomplete | not_applicable"
      reason: "str | None; obrigatório com incomplete ou not_applicable"
      failed_dependency: "Literal foundation_model_server | clay_model | embedding_search_server | global_embedding_database | None"
      embeddings: "Sequence[IslandEmbedding]; ordem do ranking das ilhas"
      matches: "Sequence[SimilarMatch]; por ilha e rank"
      metric: "str | None"
      dataset: "DatasetRef | None"
      validation: "Sequence[CompatibilityCheck]; as cinco verificações"
      per_island_status: "Mapping[str, Literal complete | incomplete]"
      data_origin: "Literal real | synthetic; adição aditiva (ADR-011)"
```

## Resumo

U4 é dono dos tipos de similaridade aprovados em Contract Design. `SimilaritySettings` e `DatabaseDeclaration` são configuração interna: a base é declarada porque `search_embeddings` não informa escopo, métrica, período nem dimensão. `data_origin` em `SimilarityResult` é a única adição ao contrato e mantém a identificação dos dados sintéticos (ADR-011).
