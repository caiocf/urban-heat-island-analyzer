# Evidências — Descoberta de Práticas

**Projeto:** Urban Heat Island Analyzer
**Tipo de projeto:** Greenfield
**Escopo:** classic
**Agente líder:** aidlc-pipeline-deploy-agent (trabalhando sozinho — colaboradores desativados para este escopo)
**Data de execução:** 2025-12-26
**Status:** Entrevista concluída — todas as 8 perguntas respondidas

---

## Fontes Inspecionadas

### Arquivos lidos

| Arquivo | Finalidade |
|---|---|
| `aidlc/spaces/default/memory/org.md` | Padrões da organização para as cinco seções de práticas |
| `aidlc/spaces/default/memory/team.md` | Verificação de práticas já afirmadas (todas as seções estavam vazias — projeto novo) |
| `.kiro/knowledge/aidlc-pipeline-deploy-agent/cicd-patterns.md` | Padrões de CI/CD e estratégias de branch |
| `.kiro/knowledge/aidlc-pipeline-deploy-agent/branching-strategies.md` | Menu de estratégias de branch e mapeamento de worktrees |
| `.kiro/knowledge/aidlc-pipeline-deploy-agent/deployment-strategies.md` | Estratégias de deploy e rollback |
| `.kiro/knowledge/aidlc-shared/rules-reading.md` | Protocolo de leitura de camadas de regras |
| `.kiro/knowledge/aidlc-shared/ai-dlc-principles.md` | Princípios metodológicos gerais |

### Artefatos brownfield disponíveis

Nenhum — projeto greenfield sem código existente.

---

## Decisões Finalizadas (Entrevista Q1–Q8)

### Q1 — Estratégia de branch

**Resposta:** A — Trunk-based development (commit direto ao `main` ou branches de vida muito curta)

**Decisão finalizada:** Trunk-based development; branches de vida curta aceitáveis mas não obrigatórios.

**Confiança:** Alta — resposta direta, sem ambiguidade.

---

### Q2 — Como as mudanças chegam ao `main`

**Resposta:** B — Push direto ao `main` (sem PR formal)

**Decisão finalizada:** Push direto ao `main`; sem processo obrigatório de revisão de código via Pull Request.

**Confiança:** Alta — alinhado com Q1 (trunk-based + equipe pequena / solo).

---

### Q3 — Walking Skeleton

**Resposta:** A — Sim, construir fatia de ponta a ponta primeiro

**Decisão finalizada:** Walking skeleton obrigatório: Landsat fetch → cálculo LST → resultado básico legível, antes de clustering/H3/embeddings.

**Confiança:** Alta — confirmado explicitamente; alinhado com a complexidade de dependências geoespaciais do projeto.

---

### Q4 — Metodologia de testes

**Resposta:** A — Test-after

**Decisão finalizada:** Test-after como metodologia principal; implementar cada camada funcional, depois escrever e executar seus testes.

**Confiança:** Alta — adequado para pipeline de dados com dependências externas (APIs NASA EarthData, datasets Landsat volumosos).

---

### Q5 — Cobertura de testes

**Resposta:** C — 80% de cobertura de linhas; CI falha se regredir

**Decisão finalizada:** Piso de 80% de cobertura de linhas no código de lógica de negócio (`src/`); gate de CI bloqueante em regressão.

**Confiança:** Alta — valor concreto e mensurável; ferramenta: pytest + coverage.py.

---

### Q6 — Deploy

**Resposta:** D — Apenas testes locais e artefatos por enquanto; sem deploy automatizado

**Decisão finalizada:** Execução local apenas; sem pipeline de CD nesta fase. Containerização Docker planejada para reprodutibilidade, mas sem publicação automatizada em registro ou agendamento de execução.

**Confiança:** Alta — projeto em fase inicial; decisão pragmática e consistente com o escopo `classic`.

---

### Q7 — Segredos

**Resposta:** A — Variáveis de ambiente em `.env` local (nunca versionadas); documentar no README

**Decisão finalizada:** Credenciais em arquivos `.env` locais (`.gitignore`d); `.env.example` no repositório documenta as variáveis necessárias.

**Confiança:** Alta — prática padrão; regra `NEVER` correspondente adicionada em `discovered-rules.md`.

---

### Q8 — Estilo de código

**Resposta:** A — Black (formatador) + Ruff (linter/import sorter), executados como pre-commit hook e em CI

**Decisão finalizada:** Black + Ruff; configurados em `pyproject.toml`; pre-commit hooks + CI enforcement a cada push.

**Confiança:** Alta — combinação moderna e bem estabelecida para Python 2024-2025.

---

## Incertezas Remanescentes

Nenhuma — todas as 8 perguntas foram respondidas e as decisões estão finalizadas.

---

## Notas

- Como o projeto é greenfield e não há código existente, todas as práticas acima são
  baseadas exclusivamente nas respostas da entrevista.
- Nenhum agente de suporte foi despachado (colaboradores desativados para o escopo `classic`).
- A decisão de deploy (Q6: apenas local, sem CD) deverá ser revisada quando o projeto
  evoluir para uma fase de execução recorrente ou compartilhada.
