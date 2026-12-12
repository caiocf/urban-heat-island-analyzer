## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-12T03:10:58Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Minor | src/urban_heat_island/adapters/overpass_direct.py > `element_to_feature` e `OverpassDirectSource.fetch` | Um único elemento Overpass com geometria malformada levanta `ToolError` e derruba a parte inteira. O erro entra na política de tentativas e o elemento não é contado em `land_cover_invalid`, ao contrário do caminho do `geo-vector`, que descarta a feição e conta. | Na validação real, tratar elemento inválido como feição com geometria `None` (cai em `invalid`/`non_polygon_dropped`) em vez de falhar a parte; ou registrar a decisão como intencional. | New |
| R-02 | Minor | src/urban_heat_island/land_cover.py > `_feature_key` e `_build_feature` | Feições sem `osm_type`/`osm_id` (possível no `geo-vector`, cuja resposta é suposição) recebem chave por hash da geometria. Se a fonte recortar a feição na borda da parte, os pedaços têm hashes diferentes e ficam como feições separadas, sem `unary_union`. O README e o código já marcam a resposta como suposição. | Confirmar na validação real (ADR-011) que o `geo-vector` devolve `osm_id` ou geometria inteira. Se não devolver, unir por vizinhança ou rejeitar a fonte. | New |
| R-03 | Minor | src/urban_heat_island/config.py > `overpass_url` | O esquema da URL não é validado: `http://` é aceito. O padrão é `https` e o `httpx` mantém a verificação TLS ligada, e chaves como `verify=false` são rejeitadas por `_INSECURE_KEYS`. O gap é o mesmo de `stac_url` em U1, não é novo. | Opcional: exigir `https` (ou `localhost`) para `overpass_url` e `stac_url` juntos, em uma única mudança. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| pytest tests/test_land_cover.py tests/test_vector_adapters.py -m "not integration" | 82 passed | Bate com o `code-summary.md` (46 + 36). |
| pytest tests -m "not integration" --cov=urban_heat_island --cov-fail-under=80 | 296 passed, 3 deselected, cobertura 96,76% | Piso de 80% atendido. Os 214 testes de U1 seguem verdes. |
| ruff check src tests | All checks passed | Sem violações. |

### Summary

Li `land_cover.py`, `overpass_direct.py` e `vector_mcp.py`. BR6.1 a BR6.9 estão implementados: só se devolve camada completa, falha de parte vira `PipelineStageError` com `failed_tile` e `tile_log`, há deduplicação por `(osm_type, osm_id)` com `unary_union`, os contadores estão sempre presentes e a procedência é registrada. A fonte sintética é recusada fora do `demo_synthetic`. Nenhum teste chama a rede: o teste de integração é pulado sem `UHI_RUN_REAL_OSM=1`, e as fixtures são escritas à mão e rotuladas como tais. Nada bloqueia U3 ou U5. A duplicata possível de prédio em `land_use_polygons` e `building_footprints` está documentada para U3 decidir.
