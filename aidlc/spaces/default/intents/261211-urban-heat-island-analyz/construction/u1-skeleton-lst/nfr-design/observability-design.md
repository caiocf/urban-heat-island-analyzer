# Design de observabilidade — U1 `u1-skeleton-lst`

## Sources

- `observability-requirements.md` de U1 (NFR7.1 a NFR7.4, NFR2.3, NFR3.7) e `reliability-requirements.md` (NFR2.1).
- `performance-requirements.md` (NFR5.1, NFR5.4) e `security-requirements.md` (NFR3.3).
- `functional-spec.md` (BR4.5, BR4.7, BR5.4, BR5.6) e `contract-summary.md` (C8 `RunRecord`, `ProvenanceEntry`, `DependencyStatus`; C10 resumo).

## Log estruturado (NFR7.1)

- Biblioteca padrão `logging`. Formato de linha: `AAAA-MM-DDTHH:MM:SSZ NIVEL run_id=<id> step=<etapa> mensagem`, em UTC.
- Dois manipuladores: stderr (nível `log_level`, padrão INFO) e `run.log` na pasta de saída. O arquivo só é criado depois de a área ser validada; antes disso as linhas vão só para stderr (BR5.6).
- Um filtro único aplica `redact_text` a cada registro antes de qualquer manipulador (NFR3.3, NFR3.7). O `run_id` entra por um adaptador de registro criado pelo `RunContext`.

## Métricas por execução (NFR7.2, NFR7.3, NFR5.4)

| Fonte | Conteúdo | Destino |
|---|---|---|
| `RunContext.step(nome)` | Início, fim e duração monotônicos da etapa | Log e `step_timings` do resumo |
| `RunRecord.counts` | Cenas candidatas, elegíveis, descartadas por motivo, pixels da janela, pixels válidos, `mask_summary`, `reflectance_clamped`, `peak_memory_mb` | Log e resumo |
| Total | Soma medida do início ao fim da execução | `total_duration_seconds` do resumo |

## Procedência e dependências (NFR2.1, NFR2.3, NFR7.4)

- `record_provenance` é chamado ao fim de cada consulta externa e do cálculo da LST, com referências sempre sanitizadas.
- `record_dependency_status` é chamado a cada passo da sonda de acesso real (credencial, MTL, ativo), inclusive em falha, com detalhe sanitizado. Esses registros alimentam o log e o resumo.
- O resumo traz cena, aquisição, provedor, coleção, coeficientes, janelas, política efetiva e a nota de método (BR5.4, BR3.13).

## Sem rastreamento nem alertas

Não há serviço monitorado. Sem rastreamento distribuído, métricas externas nem alertas. O `run_id` correlaciona o log, o resumo e o PNG (NFR1.3). Os indicadores são os de `observability-requirements.md`.
