# Requisitos de observabilidade — U1 `u1-skeleton-lst`

## Sources

- `requirements.md`: NFR2 (procedência), NFR5 (duração por etapa) e NFR7 (log com etapas, durações e contagens).
- `rules.md` e `functional-spec.md` de U1: BR4.5, BR4.7, BR5.4, BR5.6 e BR3.12.
- `contract-summary.md`: C8 (`RunRecord`, `ProvenanceEntry`, `DependencyStatus`) e C10 (resumo de execução).

## Requisitos

| ID | Requisito | Verificação |
|---|---|---|
| NFR7.1 | Log em linhas de texto, cada uma com data e hora UTC, nível, `run_id`, etapa e mensagem. Console em stderr no nível INFO; arquivo `run.log` com o mesmo conteúdo (BR5.6). O nível é configurável pela configuração (`log_level`). | Teste confere o formato das linhas e que `run.log` só existe depois de a área ser validada. |
| NFR7.2 | Cada etapa registra início, fim e duração, e o total da execução, com relógio monotônico. As durações vão para o log e para `step_timings` do resumo. | Teste com relógio simulado. |
| NFR7.3 | Contagens registradas por etapa: cenas candidatas, cenas elegíveis e descartadas por motivo, pixels da janela, pixels válidos, `mask_summary`, `counts.reflectance_clamped`. | Teste confere as contagens em uma execução com fixtures. |
| NFR7.4 | O estado de cada dependência externa (catálogo, credencial, MTL, ativo) é registrado como `DependencyStatus` sanitizado, inclusive quando a validação falha. | Teste com cada falha de BR3.12. |
| NFR2.3 | O resumo de execução traz a procedência necessária para repetir o resultado: cena, data de aquisição, provedor, coleção, coeficientes usados, janelas, política efetiva e a nota de método. | Teste de contrato dos campos do resumo (BR5.4). |
| NFR3.7 | Nenhum segredo aparece em log nem em resumo. A redação é aplicada a toda linha antes de ser escrita. | Mesmo teste de NFR3.3, sobre o log. |

## Indicadores da execução

Não há serviço monitorado, alarme nem painel. Os indicadores abaixo servem para quem executa a ferramenta e para comparar execuções.

| Indicador | Definição | Onde aparece |
|---|---|---|
| Sucesso da execução | Código de saída 0 | Console e resumo |
| Duração por etapa e total | Segundos | Log e resumo |
| Pixels válidos | `valid_pixel_count` sobre o total da janela | Log e resumo |
| Dependências indisponíveis | `DependencyStatus` com `available` falso | Log e resumo |

Rastreamento distribuído e métricas externas estão fora do escopo.
