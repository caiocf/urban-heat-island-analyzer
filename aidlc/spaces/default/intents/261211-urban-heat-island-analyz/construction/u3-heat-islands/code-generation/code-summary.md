# Resumo da geração de código — U3 `u3-heat-islands`

## Sources
`code-generation-plan.md` e `functional-design/{rules.md, entities.md, functional-spec.md}` de U3; `contract-summary.md` (C2 a C5); `decisions.md` (ADR-002, ADR-009, ADR-011).

## O que foi construído
- `src/urban_heat_island/heat_islands.py`: `HeatIslandDetector.detect(lst, land_cover, context)` e os tipos de fronteira `HeatCell`, `HeatIsland` e `DetectionResult` (com `cover_shares`, `data_origin` e a propriedade `label`).
  - BR7.1: leitura local da grade (`pixel_grid_ref`) com rasterio, centros de pixel para WGS84 por `crs.transform_points`, `h3.latlng_to_cell` (res 9) e média em precisão dupla; `excluded_cell_count` conta células com centro de pixel e nenhum pixel válido.
  - BR7.2 e BR7.3: média e desvio populacional; `threshold_unreliable` com menos de `min_valid_cells` células ou desvio zero, com as células preservadas.
  - BR7.4: `CoverIndex` monta regiões disjuntas por precedência (edificação com a união das duas fontes, depois as classes em ordem alfabética) sob um `shapely.STRtree`; `unclassified` é o restante; dominante com desempate alfabético (diferença menor que 1e-9 m2).
  - BR7.5 a BR7.9: componentes conexos por `h3.grid_disk(c, 1)`, atributos da ilha, ranking por área, LST média e `island_id` (`rank_islands`), estados `islands_detected` e `no_islands_detected`.
  - BR7.10: pré-condição `statistics_available` (`PipelineStageError`, etapa `heat-islands`, categoria `internal`), origem combinada (`synthetic` se qualquer entrada for) e `ProvenanceEntry(local_computation)` com `divergent_origins` e aviso no log.
- `src/urban_heat_island/config.py`: `DetectionSettings` e seção TOML `[detection]` (`h3_resolution` fixo em 9, `min_valid_cells` 30, inteiro maior que 0).
- `src/urban_heat_island/wiring.py`: `build_heat_island_detector` e `detect_heat_islands` (devolve `None` sem estatística; registra o rótulo sintético no log).
- `pyproject.toml` e `requirements.lock`: dependência `h3>=4,<5` (instalada a 4.5.1).
- `README.md`: seção de detecção de ilhas de calor.

## Testes
- `tests/test_heat_islands.py`: 34 testes sem rede (agregação e exclusão, nodata, limiar estrito, os dois casos de limiar não confiável, cobertura sem dupla contagem, ilhas separadas, anel, atributos, ranking com empates, nenhuma ilha, determinismo, pré-condição, origens, configuração e ligação com a cadeia sintética).
- `tests/test_heat_islands_properties.py`: propriedade 1 (ida e volta H3) e propriedade 4 (áreas, soma das participações, pares e `unclassified`).
- Comando do Unit: `.venv/bin/python -m pytest tests/test_heat_islands.py tests/test_heat_islands_properties.py -m "not integration" -p no:cacheprovider` (37 passaram).
- Suíte completa: `.venv/bin/python -m pytest tests -m "not integration" --cov=urban_heat_island --cov-fail-under=80 -p no:cacheprovider -q`: 333 passaram, 3 desmarcados, cobertura 96,82%. Black e Ruff sem pendências.

## Rastreabilidade
| Regra ou contrato | Onde |
|---|---|
| BR7.1 a BR7.3 | `_aggregate`, `HeatIslandDetector._build`, `DetectionSettings` |
| BR7.4 | `CoverIndex`, `dominant_class`, `shares_from_areas` |
| BR7.5 a BR7.9 | `_components`, `HeatIslandDetector._island`, `rank_islands` |
| BR7.10, ADR-011 | `HeatIslandDetector.detect`, `_record`, `DetectionResult.label`, `wiring.detect_heat_islands` |
| Propriedades 1 e 4 | `tests/test_heat_islands_properties.py` |

## Desvios do plano e limites
- O plano manda atualizar T4 em `tasks.md`; as linhas da U3 são T5, T6 e T7 (T4 é da U1), então as atualizadas foram essas três.
- A LandCoverLayer não guarda o CRS; as áreas por classe usam o CRS do raster (`LstRaster.crs`), o mesmo de destino que U2 recebe (premissa de `functional-spec.md`).
- `requirements.lock` leva só o hash da roda `macosx arm64` do h3 4.5.1 (a única baixada); regerar com `pip-compile --generate-hashes` para incluir as demais plataformas.
- A CLI ainda não chama a detecção (integração em U5, como em U2); a ligação fica em `wiring.detect_heat_islands`.
- Nenhuma validação com dados reais, rede ou serviço pago.
