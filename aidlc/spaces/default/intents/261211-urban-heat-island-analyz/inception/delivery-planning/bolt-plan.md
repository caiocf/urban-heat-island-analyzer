# Plano de Bolts — Urban Heat Island Analyzer

## Sources

- [Q1] Cinco Bolts, um por Unit, com o walking skeleton como primeiro marco executável. Cada Bolt tem critérios de aceitação explícitos, testes automatizados e evidência de verificação. Um único aplicativo Python modular, sem serviços implantados separadamente.
- [Q2] A validação técnica no início de cada Bolt correspondente, mais uma verificação curta de viabilidade de OQ2 durante B1, só de descoberta.
- [Q3] Mapa de dependências externas aprovado, em `external-dependency-map.md`.
- [Q4] Quatro riscos aprovados e estratégias de mitigação, em `risk-and-sequencing-rationale.md`.
- `unit-of-work.md`, `unit-of-work-dependency.md`, `unit-of-work-story-map.md`, `contract-summary.md`, `requirements.md`, `stories.md`, `components.md`, `decisions.md` (ADR-001 a ADR-010) e as práticas da equipe.

## Como ler este plano

Um Bolt é um passe de construção sobre uma parte do trabalho (aqui, um Unit), que termina em algo que roda. O walking skeleton é o primeiro corte que roda de ponta a ponta com dados reais, para provar que as peças se encaixam antes de construir o resto. A ordem entre os Bolts é única, porque o grafo de Units é uma cadeia (U1, U2, U3, U4, U5), e este plano não a altera. O grafo permite só essa ordem, e não há desvio da ordem topológica.

O código de produção só começa em Construction, depois da sua aprovação. Nenhuma tarefa está marcada como concluída.

## Visão geral

| Bolt | Unit | Marco | Histórias | Tarefas do curso | Depende de |
|---|---|---|---|---|---|
| B1 | U1 `u1-skeleton-lst` | **Walking skeleton** | US1.1, US2.1, US3.1, US9.1 (base) | T1, T2, T4 | nenhum |
| B2 | U2 `u2-land-cover` | Uso do solo | US4.1 | T3 | B1 |
| B3 | U3 `u3-heat-islands` | Ilhas de calor | US5.1 | T5, T6, T7 | B1, B2 |
| B4 | U4 `u4-similarity` | Embeddings e similaridade | US7.1 | T8, T9 | B1, B3 |
| B5 | U5 `u5-report-outputs` | CLI completa e saídas finais | US6.1, US7.1 (parte do relatório), US8.1, US9.1 (parte final) | T10 | B1, B2, B3, B4 |

## B1 — Walking Skeleton e Temperatura da Superfície Terrestre (U1)

- **Walking skeleton:** sim. Prova a integração de ponta a ponta com dados reais do Landsat até um PNG de temperatura e um resumo de execução, sobre uma área de até 0,05 grau por 0,05 grau.
- **Validação técnica no início (primeira tarefa):** acesso real aos pixels Landsat de nível 1 e os requisitos de autenticação da fonte aprovada (OQ1, ADR-008). Pedir credenciais só se forem necessárias, e nunca versioná-las nem expor tokens.
- **Verificação de viabilidade de OQ2 (só descoberta, sem construir U4 e sem bloquear o skeleton):** com chamadas de leitura baratas, registrar (1) se o Clay v1.5 está disponível e qual é o identificador de modelo aceito, (2) a disponibilidade de `geo-foundation-models` e de `geo-embedding-search`, (3) se existe uma base global de embeddings compatível, (4) a compatibilidade entre os embeddings gerados e a base, e (5) os requisitos de autenticação e de configuração. Diferenciar a conectividade do servidor MCP da disponibilidade real do modelo e da base. Sem downloads caros de modelos, grandes transferências de dados nem operações pagas na nuvem sem a sua aprovação. Os achados e as dependências não resolvidas ficam registrados como riscos técnicos explícitos. A validação completa de OQ2 é feita em B4.
- **Definition of Done (critérios de aceitação):**
  - AC1.1.1 a AC1.1.3, AC2.1.1 a AC2.1.6 e AC3.1.1 a AC3.1.5 de `stories.md` cumpridos, incluindo o caso sem pixel válido (resumo com estatísticas indisponíveis, sem PNG e execução com a categoria de falha de etapa).
  - A parte base de US9.1: política de timeout e tentativas configurável, segredos só no `.env`, procedência e tempos, escrita atômica e sanitização de segredos (C8).
  - Uma execução real, documentada, sobre a área pequena, com cena Landsat real. Sem essa evidência o corte não é declarado bem-sucedido.
- **Testes automatizados:** pytest offline com fixtures determinísticas; Hypothesis para o NDVI (propriedade 3) e, onde a função de reprojeção existir em U1, para a ida e volta de CRS (propriedade 2); testes de contrato de C1, C2, C8, C9 e dos dois arquivos de C10 do corte; mascaramento de segredos. Testes de integração com dependências reais ficam separados da suíte offline.
- **Evidência de verificação:** relatório de testes e cobertura (mínimo de 80% de linhas em `src/`), Black e Ruff passando, e o registro da execução real (cena, janelas, resumo de execução e PNG gerados).
- **Hipótese de confiança:** os pixels reais do Landsat de nível 1 são acessíveis com a configuração aprovada e o mono-window produz LST em graus Celsius plausíveis.
- **Demonstração esperada:** `python` da CLI sobre a área pequena, gerando o PNG de temperatura e o resumo de execução.

## B2 — Uso do solo e OpenStreetMap (U2)

- **Validação técnica no início:** recuperação real de dados do OpenStreetMap: contagens por camada, estabilidade da fonte e tamanho das partes (ADR-004). Pedidos particionados com verificação de completude; nunca descartar feições em silêncio; só alternativas configuráveis aprovadas.
- **Definition of Done:** AC4.1.1 a AC4.1.3 cumpridos, `LandCoverLayer` só devolvida completa, falha de parte lançando erro que nomeia a etapa, e registro de partes (`tile_log`). Evidência de uma recuperação real sobre a área pequena.
- **Testes automatizados:** pytest offline com respostas gravadas; testes de contrato de C1, C3 e C7 (lado de U2); Hypothesis para a ida e volta de CRS (propriedade 2) onde a reprojeção de geometrias for de U2. Integração real separada da suíte offline.
- **Evidência:** cobertura, Black e Ruff, e o registro da recuperação real com contagens por camada e por parte.
- **Hipótese de confiança:** o OpenStreetMap entrega uso do solo e edificações completos em partes dentro dos limites do servidor, ou a Overpass direta configurada passa a ser a principal.
- **Demonstração esperada:** uma camada de uso do solo e edificações da área pequena, com o `tile_log` e o estado de completude.

## B3 — Agregação H3 e detecção de ilhas de calor (U3)

- **Definition of Done:** AC5.1.1 a AC5.1.8 cumpridos: agregação em H3 de resolução 9, cobertura dominante, limiar de média mais 2 desvios, grupos por adjacência a distância 1 (sem DBSCAN), ranking determinístico, casos sem ilhas e de limiar não confiável.
- **Testes automatizados:** pytest offline com grades fixas; Hypothesis para a ida e volta do índice H3 (propriedade 1) e para os invariantes equivalentes da classificação local (propriedade 4); testes de contrato de C2, C3, C4 e C5 (lado de U3). Conferência por amostra com `geo-index` só em desenvolvimento.
- **Evidência:** cobertura, Black e Ruff, e uma execução sobre a LST e o uso do solo reais da área pequena, com as ilhas e o ranking registrados.
- **Hipótese de confiança:** com a LST e o uso do solo reais, a detecção por adjacência H3 é determinística e produz ilhas coerentes, e o caso de limiar não confiável aparece quando esperado.
- **Demonstração esperada:** a lista ordenada de ilhas de calor da área pequena, com métricas e cobertura dominante.

## B4 — Embeddings geoespaciais e similaridade global (U4)

- **Validação técnica no início (completa):** Clay v1.5 em `geo-foundation-models` (identificador e aceitação do tile), funcionamento de `geo-embedding-search` e uma base global de embeddings compatível, distinguindo a conectividade do MCP da disponibilidade real do modelo e da base (OQ2, ADR-007). O resultado da verificação curta de B1 é o ponto de partida.
- **Definition of Done:** AC7.1.1 a AC7.1.5 cumpridos. Com a validação aprovada: embeddings Clay v1.5 das 5 maiores ilhas e as 3 melhores correspondências de cada uma. Sem ela: `SimilarityResult` com `status='incomplete'` e `failed_dependency`, sem fabricar nada. Uma análise incompleta não é relatada como cumprimento do requisito de embeddings do curso. Criar ou povoar uma base global só com aprovação de escopo.
- **Testes automatizados:** pytest offline com respostas gravadas dos três estados (completa, incompleta, não aplicável) e de cada valor de `failed_dependency`; testes de contrato de C4 e C6 (lado de U4). Integração real separada.
- **Evidência:** cobertura, Black e Ruff, e o registro da validação real de OQ2 (disponível ou não, com o motivo).
- **Hipótese de confiança:** o Clay v1.5 e uma base global compatível existem e são utilizáveis, ou a falta deles aparece como estado incompleto explícito.
- **Demonstração esperada:** o `SimilarityResult` de uma execução real com as ilhas de B3, em um dos três estados.

## B5 — Relatório final, mapa de calor e CLI completa (U5)

- **Definition of Done:** AC6.1.1 a AC6.1.3, AC7.1.5 (parte do relatório), AC8.1.1 a AC8.1.5 e AC9.1.1 a AC9.1.6 cumpridos. A CLI completa grava o GeoJSON das ilhas, o mapa de calor H3, o PNG final e o relatório com sugestões de mitigação (sem afirmar redução de temperatura). Com similaridade ausente ou incompleta, as saídas geoespaciais válidas são geradas, o relatório marca o estado e a CLI termina com o código de execução parcial (ADR-010). O `PipelineCli` decide o código de saída, e o `OutputWriter` só gera artefatos.
- **Testes automatizados:** pytest offline; testes de contrato de C5, C6, C9 e C10 (conformidade com a RFC 7946, orientação dos anéis, tabela de desfechos e códigos de saída); teste de integração do pipeline completo com `LandCoverProvider` real e fontes gravadas; cobertura mínima de 80% em `src/` sobre o conjunto todo.
- **Evidência:** cobertura, Black e Ruff, e uma execução real completa sobre a área pequena (ou sobre a área padrão, se a pessoa aprovar), com os arquivos gerados e o estado de cada desfecho testado.
- **Hipótese de confiança:** o pipeline completo roda localmente de ponta a ponta com dados reais e se comporta como documentado nos casos de borda, inclusive no parcial.
- **Demonstração esperada:** a CLI gerando todas as saídas e o relatório.

## Construção: ordem e execução

- Iteração: um Unit por vez, em sequência (`unit-major`, execução serial), com um ponto de verificação ao fim de cada Unit. O walking skeleton (U1) completa todas as suas etapas de construção antes dos demais Units.
- Os cinco Bolts correspondem aos cinco Units. Não há Bolts em paralelo, porque cada Unit depende dos anteriores.
- Tarefas: o `tasks.md` consolidado é gerado ou mantido de forma incremental nas etapas de planejamento de Code Generation, com os T1 a T10 do curso, os Units e Bolts, a rastreabilidade para requisitos e histórias, as dependências, as oportunidades sequenciais e paralelas (em nível de tarefa, dentro das restrições dos Units), os pré-requisitos técnicos, os critérios de aceitação, as tarefas de teste automatizado e o estado real de conclusão. Nenhuma tarefa é marcada como concluída antes da implementação e da verificação.
- Comando de verificação da construção: ainda não existe um check executável (projeto sem código). A seleção fica adiada, e o primeiro ponto de verificação perguntará antes de verificar. Ver `risk-and-sequencing-rationale.md`.
