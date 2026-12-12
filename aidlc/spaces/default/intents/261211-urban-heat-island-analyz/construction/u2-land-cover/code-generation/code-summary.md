# Resumo da geração de código — U2 `u2-land-cover`

## Sources

`code-generation-plan.md` e `unit-test-instructions.md` de U2; `functional-spec.md` (incluindo "Esclarecimentos da revisão"), `rules.md` (BR6.1 a BR6.9) e `entities.md`; `contract-summary.md` (C1, C3, C8, C11); `decisions.md` (ADR-004, ADR-011); código de U1 reutilizado (`context`, `resilience`, `redaction`, `errors`, `crs`, `config`, `wiring`, `demo_synthetic`, `adapters/mcp_client`, `adapters/http_errors`).

## Arquivos

| Arquivo | Ação | Conteúdo |
|---|---|---|
| `src/urban_heat_island/land_cover.py` | criado | `LandCoverProvider`, `LandCoverLayer`, `TileRecord`, `classify`, `root_tiles`, `split_tile` |
| `src/urban_heat_island/adapters/vector_mcp.py` | criado | `VectorMcpSource` sobre `geo-vector` `vector_features`; detecção de recusa por limite; `osm_type` e `osm_id` |
| `src/urban_heat_island/adapters/overpass_direct.py` | criado | `OverpassDirectSource` (httpx, Overpass QL, `out geom`), conversão de vias e relações em GeoJSON |
| `src/urban_heat_island/ports.py` | modificado | `FeatureBatch`, `VectorSourcePort` (`data_origin`, `source_name`, `reference`, `source_notes`, `fetch`) |
| `src/urban_heat_island/config.py` | modificado | `[backend] vector` e `overpass_url`; `[land_cover]` (`LandCoverSettings`); `[mcp.geo-vector]`; `to_mapping` ampliado; duas linhas de comentário quebradas (E501 antigo) |
| `src/urban_heat_island/wiring.py` | modificado | `build_vector_source`, `build_land_cover_provider`, `build_demo_land_cover_provider` (ajudas para U5; o fluxo da CLI de U1 não mudou) |
| `src/urban_heat_island/demo_synthetic.py` | modificado | `SyntheticVectorSource` (blocos e edificações determinísticos, rótulo `SINTÉTICO, NÃO É OBSERVAÇÃO REAL`) |
| `src/urban_heat_island/adapters/mcp_client.py` | modificado | parâmetros opcionais `stage` e `unconfigured_remediation` (padrões iguais ao comportamento anterior) |
| `src/urban_heat_island/adapters/raster_gdal.py` | modificado | só quebra de linha de docstring (E501 antigo) |
| `tests/test_land_cover.py` | criado | 46 testes (inclui a propriedade Hypothesis de reprojeção) |
| `tests/test_vector_adapters.py` | criado | 36 testes (porta, `geo-vector`, Overpass, configuração, ligação) |
| `tests/integration/test_real_osm.py` | criado | 1 teste real, pulado sem `UHI_RUN_REAL_OSM=1` |
| `tests/fixtures/osm/` | criado | 5 respostas de exemplo escritas à mão e `README.md` |
| `README.md`, `aidlc/.../tasks.md` | modificados | seção do OpenStreetMap; linha T3 |

## Decisões

- **Porta em `ports.py`**: `VectorSourcePort` e `FeatureBatch` ficam com as outras portas, não em `land_cover.py`, para os adaptadores não importarem o provedor.
- **Tentativas**: o provedor chama `call_with_policy` de U1 com o `sleep` injetável no construtor (`LandCoverProvider(source, settings, sleep=...)`), sem alterar `RunContext`.
- **Recusa da fonte sintética (BR6.9)**: `load` lê `context.config["demo_synthetic"]` (já definido por `build_demo_context`). Fonte sintética sem esse marcador falha antes de qualquer pedido, com `PipelineStageError(land-cover, validation)`.
- **Junção (BR6.3)**: chave `(osm_type, osm_id)` com reserva por hash da geometria normalizada (6 casas). Cópias idênticas valem uma; peças diferentes da mesma chave são unidas por `unary_union` antes do recorte. Saída ordenada pela chave (id completado com zeros à esquerda, para ordem numérica).
- **Classificação (BR6.5)**: camada `building` é sempre `building`; na camada `land_use` a tag `building` (diferente de `no`) também vence, como diz a regra. Isso pode repetir um prédio em `land_use_polygons` e `building_footprints`; U3 decide como tratar.
- **Contadores**: `land_cover_non_polygon_dropped`, `land_cover_clipped_out`, `land_cover_invalid` (sempre presentes, mesmo com 0), mais `land_cover_land_use_features`, `land_cover_building_features`, `land_cover_tiles_requested`, `land_cover_tiles_subdivided` e `land_cover_requests_<camada>`. A procedência (`ProvenanceEntry`, `openstreetmap`) leva as mesmas contagens e `tile_feature_counts` por parte.
- **Falhas**: `failed_tile` e `tile_log` (JSON) vão em `PipelineStageError.detail`; categoria `data_unavailable` para limite na profundidade máxima e teto de chamadas, `source_unavailable` para fonte fora do ar. A ação sugerida alterna entre `overpass` e `geo-vector`.
- **Partes**: id raiz `t<ix>-<iy>`, filhas `<pai>.<0..3>`; partes que não tocam a área (GeoJSON em L) não são pedidas.
- **`geo-vector`**: `LAYER_FILTERS` (`landuse`, `building`), a forma da resposta e o texto de limite (`is_limit_refusal`) são suposições, marcadas no código e no README.
- **`crs.transform_geometry`** já existia em U1; foi reutilizada sem mudança.

## Números reais de teste

| Comando | Resultado |
|---|---|
| Comando do Unit (`tests/test_land_cover.py tests/test_vector_adapters.py -m "not integration"`) | 82 passaram (46 + 36) |
| Suíte completa com cobertura (`tests -m "not integration" --cov=urban_heat_island --cov-fail-under=80`) | 296 passaram, 3 desmarcados (integração), cobertura 96,76% (piso 80% mantido) |
| Os 214 testes de U1 | continuam verdes |
| `black --check src tests` | 42 arquivos sem mudança |
| `ruff check src tests` | All checks passed |
| `tests/integration/test_real_osm.py -m integration` | 1 skipped (sem `UHI_RUN_REAL_OSM=1`) |

Cobertura por arquivo novo: `land_cover.py` 98%, `vector_mcp.py` 100%, `overpass_direct.py` 98%, `demo_synthetic.py` 100%, `ports.py` 100%; `wiring.py` 88% (ramos antigos de U1 sem teste e `build_tools`).

## Testes não executados

- `tests/integration/test_real_osm.py`: não executado com rede, por ADR-011 (validação real adiada) e porque não há opt-in. Aparece como `skipped`, nunca como aprovado.
- `tests/integration/test_real_landsat.py` (U1): pulado, sem `USGS_TOKEN`, fora do escopo de U2.
- Nenhum teste chamou OpenStreetMap, `geo-vector` ou Overpass. As respostas em `tests/fixtures/osm/` foram escritas à mão a partir do formato documentado; não são capturas reais.

## Desvios do plano

- `ports.py`, `adapters/mcp_client.py` e `adapters/raster_gdal.py` não estavam na lista "Touches". `mcp_client.py` ganhou dois parâmetros opcionais para o erro de servidor não configurado nomear a etapa `land-cover` e a ação certa (comportamento anterior preservado). `raster_gdal.py` e duas linhas de comentário de `config.py` só foram reformatados porque o Ruff já falhava neles (E501) antes desta geração.
- O plano citava "cerca de 30 testes"; foram 82 com a parametrização (o piso de 5 a 8 por componente está atendido).
- Passo 1 do plano tem o nome `[backend] vector` e `[land_cover]`; acrescentei também `[backend] overpass_url` (padrão `https://overpass-api.de/api/interpreter`) para a Overpass ser configurável.
- Cada chamada ao `geo-vector` abre um processo MCP (comportamento herdado do `McpToolClient`); com muitas partes isso pode ser lento. Não medido, a confirmar na validação real.

## Assumptions & Open Questions

- [assumption] Camadas, resposta e recusa por limite do `geo-vector`, e o formato da Overpass, estão como no código e no README; confirmados só na validação real (ADR-011).
- [assumption] Valores 0,01 grau, 2.000 feições, profundidade 4 e teto de 2.000 chamadas continuam provisórios (ADR-004).
