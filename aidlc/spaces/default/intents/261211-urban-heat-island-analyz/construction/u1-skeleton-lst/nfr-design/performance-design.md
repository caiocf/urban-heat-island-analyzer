# Design de desempenho — U1 `u1-skeleton-lst`

## Sources

- `performance-requirements.md` de U1 (NFR5.1 a NFR5.4, NFR6.1, NFR6.2) e `scalability-requirements.md` (NFR8.2, NFR8.3).
- `reliability-requirements.md` e `security-requirements.md` (NFR5.3, NFR3.8) para tempos limite e tentativas.
- `functional-spec.md` (BR3.1 a BR3.5, BR4.5, BR5.3) e `contract-summary.md` (C8 `TimeoutPolicy`, C10 PNG).

## Decisões

| Tema | Design | Requisitos |
|---|---|---|
| Leitura de pixels | Leitura por janela das bandas 10, 4, 5 e QA_PIXEL, nunca a cena inteira. A janela é calculada uma vez (BR3.1) e reutilizada nas quatro leituras. Sem cache em disco entre execuções. | NFR8.2 |
| Cálculo | Operações vetorizadas em `numpy`, sem laços por pixel. Uma banda por vez: calcula, libera os intermediários (`del`) antes da próxima, e combina só ao final. | NFR5.4, NFR6.2 |
| Precisão | `float64` no cálculo, `float32` no raster gravado, estatísticas sobre o `float64`. | NFR6.2 |
| Medição de tempo | `time.monotonic()` em `RunContext.step()`; etapas `aoi`, `scene-selection`, `lst`, `write-outputs` e total. | NFR5.1 |
| Medição de memória | Pico de memória residente do processo ao fim da etapa `lst`, por `resource.getrusage` (a unidade é bytes no macOS e KiB no Linux, convertida em `peak_memory_mb`), gravado em `counts` e no log. Aviso no log acima de 1.536 MB, sem falha. | NFR5.4 |
| Chamadas externas | Timeout e tentativas pela política única do `RunContext` (`resilience.call_with_policy`), inclusive em `rasterio` e GDAL. | NFR5.3 |
| PNG | `matplotlib` com backend `Agg`, figura de 1200 por 900 pixels, mapa de cores contínuo, legenda em °C, máscaras transparentes. | NFR6.1 |
| Unidade e casas decimais | Raster: marca de metadados `units=degC` e `nodata=-9999.0`. Resumo: LST com 2 casas decimais seguida de `°C`. PNG: legenda `LST (°C)`. Log: 1 casa decimal. | NFR6.1 |
| MTL | Baixado uma vez por execução e mantido em memória. | NFR5.3 |

## Orçamento por etapa (informativo, NFR5.2)

O tempo do corte de 0,04 grau é dominado pela busca STAC e pelo download autenticado. O cálculo local de cerca de 17.000 pixels e o PNG levam segundos. Os tempos medidos entram no resumo e servem de referência.

## O que não se faz

Sem cache persistente, sem paralelismo e sem processamento em faixas. Nenhum deles é necessário para a área de Denver (1,3 milhão de pixels). Se a medição de memória passar do objetivo, o processamento em faixas é uma mudança proposta à pessoa, não automática.
