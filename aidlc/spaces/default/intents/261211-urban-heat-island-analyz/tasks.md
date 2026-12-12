# Tarefas do curso (T1 a T10) mapeadas para os Units

Gerado na geração de código de U1 (2026-12-11). Regra: nada é marcado como concluído sem implementação **e** validação reais. Fontes: `inception/units-generation/unit-of-work.md`, `requirements.md`, `decisions.md` (ADR-011).

Legenda de estado: **implementado, validação real adiada** (código e testes sem rede passam; a validação contra a fonte real não foi feita) · **não iniciado** (Unit ainda não gerado).

## Tarefas

| Tarefa | Descrição (curso) | Unit | Componente | Estado | Depende de | Requisitos |
|---|---|---|---|---|---|---|
| T1 | Esquema e validação da AOI | U1 | `AreaOfInterest` (`aoi.py`, `crs.py`) | Implementado, validação real adiada (não depende de fonte externa: 34 testes sem rede, inclui a propriedade de CRS) | nenhuma | FR1.1 a FR1.4 |
| T2 | Busca STAC de cenas térmicas | U1 | `LandsatSceneSelector` (`scene.py`), adaptadores STAC | Implementado, validação real adiada (catálogo simulado só em teste; a busca pública foi observada na sonda, a cena real não foi processada) | T1 | FR2.1 a FR2.9 |
| T3 | Consulta vetorial de uso do solo e edificações | U2 | `LandCoverProvider` (`land_cover.py`), adaptadores `geo-vector` e Overpass | Implementado, validação real adiada (82 testes sem rede com respostas de exemplo escritas à mão; nenhuma chamada real ao OpenStreetMap; teste de integração `tests/integration/test_real_osm.py` pulado sem `UHI_RUN_REAL_OSM=1`; ainda não chamado pela CLI, integração em U5) | T1 | FR4 |
| T4 | Cálculo da LST a partir das bandas térmicas | U1 | `LstCalculator` (`lst.py`, `mtl.py`) | Implementado, validação real adiada (fórmulas e máscara testadas com fixtures; MTL e pixels reais não lidos: falta `USGS_TOKEN`) | T2 | FR3.1 a FR3.8, FR9.6 |
| T5 | Agregar a LST na grade H3 | U3 | `HeatIslandDetector` (`heat_islands.py`) | Implementado, sem validação real (cálculo local testado com rasters e polígonos de teste; 37 testes sem rede; ainda não chamado pela CLI, ligação em `wiring.detect_heat_islands`, integração em U5) | T4 | FR5 |
| T6 | Junção espacial da LST com o uso do solo | U3 | `HeatIslandDetector` (`CoverIndex`) | Implementado, sem validação real (cobertura por célula sem dupla contagem testada com polígonos de teste e propriedade Hypothesis 4) | T3, T5 | FR5 |
| T7 | Detectar e agrupar ilhas de calor | U3 | `HeatIslandDetector` | Implementado, sem validação real (limiar, ilhas por adjacência H3, atributos e ranking testados com dados de teste; dados sintéticos rotulados, ADR-011) | T6 | FR5 |
| T8 | Embeddings dos principais agrupamentos | U4 | `SimilaritySearch` | Não iniciado | T7 | FR6 |
| T9 | Busca global de padrões semelhantes | U4 | `SimilaritySearch` | Não iniciado | T8 | FR6 |
| T10 | Relatório e mapa de calor | U5 | `OutputWriter`, `MitigationAdvisor` | Não iniciado. A parte inicial (PNG de LST e resumo) existe em U1: implementada, validação real adiada | T7, T9 | FR7, FR8 |

Também em U1 (base compartilhada): CLI `uhi-analyzer`, `RunContext`, redação de segredos, resiliência, escrita atômica e o modo `--demo-synthetic` (ADR-011): implementado e testado, sem rede. Esses itens não são tarefas do curso.

## Validações externas adiadas (etapa final de integração)

| Validação | Unit | O que falta | Como validar |
|---|---|---|---|
| OQ1: acesso ao Landsat com credencial (autenticação por Bearer, MTL, janela 16 por 16, erros reais do GDAL, chaves dos ativos) | U1 | `USGS_TOKEN` no `.env`. Já observado sem credencial: busca STAC pública funciona e o download anônimo responde 302 para o login do USGS | `python -m urban_heat_island.probe` e `pytest tests/integration -m integration` (hoje: 2 testes pulados) |
| ADR-004: OpenStreetMap em pedidos limitados (contagens por camada, estabilidade, tamanho das partes) | U2 | Execução real contra a fonte | Teste de integração de U2 |
| Servidores MCP (`geo-stac` já usado na sonda; `geo-vector`, `geo-index`, `geo-embedding-search`, `geo-foundation-models`) | U1 a U4 | Validar cada servidor com chamada real e registrar `DependencyStatus` | Testes de integração por Unit |
| OQ2: Clay v1.5 em `geo-foundation-models` e base global de embeddings compatível | U4 | Identificador do modelo, aceitação de Landsat, base global existente | Teste de integração de U4. Sem isso, nenhuma busca global é afirmada |

## Rastreabilidade resumida

U1 cobre US1.1 (T1), US2.1 (T2), US3.1 (T4) e a parte base de US9.1. O detalhe por critério fica em `construction/u1-skeleton-lst/code-generation/` (plano, `code-summary.md`) e na rastreabilidade do estágio.
