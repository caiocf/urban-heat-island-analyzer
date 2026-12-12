# Alocação por Bolt — Urban Heat Island Analyzer

## Sources

- `bolt-plan.md` (os cinco Bolts) e as práticas da equipe em `team-practices.md`.
- O estágio de formação de equipe (Team Formation) não existe neste plano de trabalho, então a alocação usa a regra do plano: o agente desenvolvedor, em IA, constrói todos os Bolts.

## Alocação

Cada Bolt é construído por um mob (um grupo que trabalha junto num mesmo item). Neste plano, o mob de cada Bolt é o agente desenvolvedor (`aidlc-developer-agent`), em IA, com a pessoa como aprovadora dos pontos de verificação e dos portões. Quem constrói os Units não é uma decisão deste estágio.

| Bolt | Unit | Quem constrói | Quem aprova | Observações |
|---|---|---|---|---|
| B1 | U1 `u1-skeleton-lst` | Agente desenvolvedor (IA) | A pessoa | Precisa das credenciais do Landsat, fornecidas pela pessoa e fora do repositório |
| B2 | U2 `u2-land-cover` | Agente desenvolvedor (IA) | A pessoa | Depende da estabilidade da API pública do OpenStreetMap |
| B3 | U3 `u3-heat-islands` | Agente desenvolvedor (IA) | A pessoa | Sem dependência externa |
| B4 | U4 `u4-similarity` | Agente desenvolvedor (IA) | A pessoa | Depende de OQ2; a análise pode terminar incompleta |
| B5 | U5 `u5-report-outputs` | Agente desenvolvedor (IA) | A pessoa | Sem dependência externa nova |

Há uma só equipe e os Bolts são sequenciais, então não há quadro de programa (Program Board) com várias equipes.
