# Mapa de Histórias para Units — Urban Heat Island Analyzer

## Sources

- `stories.md` (US1.1 a US9.1), `unit-of-work.md` e `unit-of-work-dependency.md`.
- [Q1] a [Q3]: respostas em `units-generation-questions.md`.

Cada Unit nomeado numa linha traça, em Functional Design, todos os critérios de aceitação dessa história. Um Unit só aparece numa linha quando implementa parte dela.

## Mapa

| Story | Units | Directory | Reached through |
|---|---|---|---|
| US1.1 | U1 | u1-skeleton-lst | — |
| US2.1 | U1 | u1-skeleton-lst | — |
| US3.1 | U1 | u1-skeleton-lst | — |
| US4.1 | U2 | u2-land-cover | interface |
| US5.1 | U3 | u3-heat-islands | interface |
| US6.1 | U5 | u5-report-outputs | — |
| US7.1 | U4; U5 | u4-similarity; u5-report-outputs | — |
| US8.1 | U5 | u5-report-outputs | — |
| US9.1 | U1; U5 | u1-skeleton-lst; u5-report-outputs | — |

Reached through: interface (US4.1 e US5.1 são chamadas pelo `PipelineCli`, que a CLI de U1 e U5 fornece; não têm tela, comando nem endpoint próprio).

## Linhas que atravessam Units

- **US7.1:** U4 gera os embeddings, busca as correspondências e expõe o estado da similaridade. U5 consome esse estado, grava a seção do relatório como incompleta quando for o caso e define o código de saída de execução parcial (AC7.1.5, ADR-010). Os critérios de geração e de busca (AC7.1.1 a AC7.1.4) são de U4, e em U5 constam como não aplicáveis, com a justificativa de que são implementados em U4.
- **US9.1:** U1 entrega o `RunContext` com a política de tentativas e timeouts, os segredos, a procedência, os tempos e a escrita atômica do corte. U5 completa a reprodutibilidade do pipeline inteiro, a qualidade de código e o relatório com a política efetiva e o comportamento com dependência indisponível. Os critérios que valem só para um deles (por exemplo, AC9.1.3 em U1) constam como não aplicáveis no outro.

**Relação com `traceability.json`:** o arquivo de rastreabilidade aceita um só Unit por história. Por isso ele nomeia o Unit principal de US7.1 (U4) e de US9.1 (U1). A participação de U5 nas duas histórias fica registrada neste mapa, que é a fonte da divisão entre Units.

Nenhuma história foi dada a um Unit já terminado: U5 estende o `PipelineCli` e o `OutputWriter` de U1 por novos passos e módulos, sem alterar as histórias de U1.

## Ordem de implementação dentro de cada Unit

Esta ordem é interna a cada Unit e não escolhe uma ordem entre Units (isso é de Delivery Planning).

| Unit | Ordem interna dos componentes |
|---|---|
| U1 | `RunContext` e camada de integração, `PipelineCli` mínimo, `AreaOfInterest`, `LandsatSceneSelector`, `LstCalculator`, `OutputWriter` do corte |
| U2 | `LandCoverProvider`: partes e camadas, junção com deduplicação, preparação das geometrias, registro de completude |
| U3 | `HeatIslandDetector`: agregação H3, cobertura por célula, limiar, adjacência, ranking |
| U4 | `SimilaritySearch`: validação de compatibilidade, embeddings, busca, estado da análise |
| U5 | `MitigationAdvisor`, `OutputWriter` final, `PipelineCli` completo |

## Verificação de cobertura

- Cada uma das nove histórias (US1.1 a US9.1) está atribuída a pelo menos um Unit.
- Cada Unit tem pelo menos uma linha: U1 (US1.1, US2.1, US3.1, US9.1), U2 (US4.1), U3 (US5.1), U4 (US7.1), U5 (US6.1, US7.1, US8.1, US9.1).
- Os sete requisitos do curso continuam cobertos pelas mesmas histórias de `stories.md` (REQ-1 a US1.1, REQ-2 a US2.1, REQ-3 a US3.1, REQ-4 a US4.1 e US5.1, REQ-5 a US5.1 e US6.1, REQ-6 a US7.1, REQ-7 a US6.1 e US8.1).
- Nenhum mockup foi produzido (Refined Mockups foi pulado): não há tela ou comando de interface a atribuir.
