# Especificação funcional — U2 `u2-land-cover`

## Sources

- `unit-of-work.md` (U2), `unit-of-work-story-map.md` e `stories.md` (US4.1: AC4.1.1 a AC4.1.3).
- `requirements.md` (FR4.1 a FR4.4, FR4.6, FR9.6), `components.md` (`LandCoverProvider`) e `contract-summary.md` (C1, C3, C7, C8, C11).
- `decisions.md` (ADR-003, ADR-004, ADR-009, ADR-011) e `entities.md` e `rules.md` desta pasta.

## Escopo

U2 implementa `LandCoverProvider.load(area, target_crs, context) -> LandCoverLayer` (contrato C1). Não lê pixels de LST e não classifica células H3 (U3). Reutiliza `RunContext`, a política de tentativas, a redação e o módulo de CRS de U1. A validação real da fonte (contagens, estabilidade, tamanho das partes, ADR-004) está adiada por ADR-011: os testes usam respostas gravadas e o modo `--demo-synthetic` usa dados sintéticos rotulados.

## Fluxo

1. Montar as partes do bbox (BR6.2) para as camadas `land_use` e `building`.
2. Para cada parte e camada, chamar a porta de dados vetoriais com `call_with_policy`. Em limite excedido, subdividir; em falha, parar (BR6.2, BR6.4).
3. Juntar e deduplicar (BR6.3), classificar (BR6.5), validar, recortar e reprojetar (BR6.6).
4. Registrar procedência e contagens (BR6.7) e devolver `LandCoverLayer` com `completeness_status=complete`.

## Portas e adaptadores

| Porta | Implementação | Escolha |
|---|---|---|
| `VectorSourcePort.fetch(bbox, layer, max_features) -> FeatureBatch` | `adapters/vector_mcp.py` (`geo-vector` `vector_features`) | Padrão |
| idem | `adapters/overpass_direct.py` (`httpx`, consulta Overpass QL) | Só por `[backend] vector = "overpass"` |
| idem | `demo_synthetic.SyntheticVectorSource` | Só com `--demo-synthetic` |

`FeatureBatch` tem `features` (GeoJSON em WGS84) e `limit_exceeded` (bool). Cada feição traz as propriedades `osm_type` e `osm_id` quando a fonte as fornece; o hash de geometria é só a reserva (BR6.3), e os dois caminhos são testados. O adaptador traduz a recusa por limite do servidor em `limit_exceeded=True`; nenhuma outra resposta é interpretada como limite.

## Estados

| Situação | Resultado |
|---|---|
| Todas as partes completas | `LandCoverLayer` completa (pode ter zero feições) |
| Parte excede o limite na profundidade máxima | `PipelineStageError(land-cover, data_unavailable)` com `tile_log` |
| Fonte indisponível depois das tentativas | `PipelineStageError(land-cover, source_unavailable)` |

## Esclarecimentos da revisão

- **Geometria que cruza partes (BR6.3):** se a fonte devolve geometrias inteiras, mantém-se uma. Se devolve geometrias recortadas pela parte, as peças com o mesmo `(osm_type, osm_id)` são unidas (`unary_union`) antes do recorte final pela área, para que nenhuma feição fique truncada. Teste com feição na borda entre duas partes.
- **Contadores (BR6.6, BR6.7):** `non_polygon_dropped`, `clipped_out` e `invalid` são registrados pelo `LandCoverProvider` em `RunContext.record.counts` (prefixo `land_cover_`) e na procedência, e U5 os lê do `RunRecord` para o relatório.
- **Teto de chamadas (BR6.2):** `max_requests_per_layer` (padrão 2.000) configurável; acima dele a etapa falha nomeando o teto e sugerindo `[backend] vector = "overpass"` (ADR-004).
- **Origem da porta (BR6.9):** `VectorSourcePort` tem o atributo `data_origin` (`real` ou `synthetic`).
- **CRS:** reprojeção por `crs.transform_geometry(geometry, "EPSG:4326", target_crs)` do módulo de U1.

## Integração com a CLI

O `PipelineCli` chama U2 depois de U1, entregando `AreaDefinition` e `LstRaster.crs`. No corte de U1 (`skeleton_completed`) U2 não é chamado; U5 integra a chamada no pipeline completo (C7). Até U5, U2 é testado diretamente.

## Testes

Unitários e de contrato sem rede (respostas gravadas): partes e subdivisão, limite na profundidade máxima, deduplicação, classificação por tag, geometria inválida, recorte e reprojeção, camada vazia, fonte indisponível, modo sintético rotulado. Propriedade Hypothesis 2 (ida e volta de CRS) aplicada à reprojeção de geometrias. Teste de integração real marcado `integration`, adiado.

## Assumptions & Open Questions

- [assumption] Tamanho de parte de 0,01 grau, limite de 2.000 feições e profundidade 4 são padrões provisórios, confirmados na validação real (ADR-004, adiada por ADR-011).
- [assumption] O formato da recusa por limite do `geo-vector` e da Overpass é tratado por adaptador; os textos reais são confirmados na validação real.
