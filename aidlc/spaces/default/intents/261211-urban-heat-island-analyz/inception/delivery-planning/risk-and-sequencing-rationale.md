# Racional de Risco e Sequência — Urban Heat Island Analyzer

## Sources

- [Q1] a [Q4]: respostas em `delivery-planning-questions.md`.
- `unit-of-work-dependency.md` (o grafo de Units), `bolt-plan.md` e `external-dependency-map.md`.

## Heurística de sequência

A ordem entre os Bolts não é uma escolha econômica livre: o grafo de Units é uma cadeia (U1, U2, U3, U4, U5, com U5 dependendo diretamente de todos os anteriores), então só existe uma ordem. O plano **não desvia da ordem topológica**, e por isso não há desvio a justificar.

Dentro dessa ordem, o argumento que sustenta o plano é o do **walking skeleton primeiro** (Cockburn): o primeiro Bolt é o menor corte executável que prova a integração de ponta a ponta com dados reais. Isso segue a prática da equipe e a sua resposta em Q1. Um argumento de **risco primeiro** (Boehm) é aplicado de forma limitada, sem mudar a ordem: a validação técnica fica no início do Bolt que depende dela, e a verificação curta de viabilidade de OQ2 acontece durante B1 (Q2), para descobrir cedo o risco mais distante sem construir U4 antes da hora e sem bloquear o skeleton. Não se usa pontuação formal (WSJF), porque a ordem já está fixada pelo grafo.

## Riscos aprovados

| # | Risco | Probabilidade | Impacto | Bolt | Mitigação |
|---|---|---|---|---|---|
| 1 | Acesso autenticado aos pixels Landsat de nível 1 falha ou exige credenciais que não estão disponíveis | Média | Alto: bloqueia o skeleton e os Bolts seguintes | B1 | Validar o acesso real como primeira tarefa; pedir credenciais só se necessárias; começar pela área pequena; nunca versionar credenciais nem expor tokens; não declarar sucesso sem dados reais |
| 2 | Volume de feições e instabilidade da fonte do OpenStreetMap | Alta | Médio: atrasa B2 e pode exigir a Overpass direta | B2 | Pedidos particionados com verificação de completude; nunca descartar feições em silêncio; só alternativas configuráveis aprovadas; evitar downloads e pedidos repetidos |
| 3 | O Clay v1.5 ou uma base global de embeddings compatível não existe ou não é compatível | Alta | Médio: B4 entrega a análise incompleta (não bloqueia as saídas geoespaciais) | B1 (descoberta curta) e B4 (validação completa) | Verificação curta em B1 sem implementar U4 e sem downloads caros; distinguir a conectividade do MCP da disponibilidade real; sem trocar de modelo; sem criar ou povoar base global sem aprovação de escopo; sem fabricar resultados; estado incompleto explícito (ADR-010) |
| 4 | A cobertura de 80% em `src/` é difícil com dados reais pesados | Média | Médio | Todos | Testes offline com fixtures determinísticas e entradas geradas (pytest e Hypothesis); integração com dados reais separada da suíte offline; dados sintéticos só em testes, nunca como substituto não declarado de dados reais; não reduzir o limite para passar |

## Estratégias de mitigação transversais

- Começar pela área pequena do walking skeleton (até 0,05 grau por 0,05 grau).
- Validar as dependências externas reais de forma incremental e evitar downloads e pedidos desnecessários ou repetidos.
- Manter evidência de execução reproduzível.
- Manter credenciais e tokens fora do controle de versão, com logs e mensagens de erro sanitizados.
- Manter a aplicação executável localmente, sem infraestrutura nem arquitetura desnecessária.
- Evitar rodadas repetidas de revisão do AI-DLC para questões apenas cosméticas.

## Estratégia de testes

- pytest para testes automatizados, Hypothesis para testes baseados em propriedades, pytest-cov para cobertura (mínimo de 80% de linhas em `src/`), Black e Ruff, em pre-commit e em CI.
- Hypothesis com 100 exemplos por propriedade no perfil inicial e um perfil estendido de até 1.000, com encolhimento (shrinking) e execução reproduzível.
- Quatro propriedades preservadas, com a posse aprovada: ida e volta do índice H3 (U3), ida e volta de CRS (U1, U2 e, se for o caso, U3, a decidir em Functional Design), faixa válida do NDVI (U1) e cardinalidade da junção espacial ou os invariantes equivalentes da classificação local (U3).
- Testes de integração com dependências reais ficam separados da suíte offline, e o walking skeleton e as validações de integração relevantes usam dados reais.

## Diferenças em relação ao curso

A decomposição T1 a T10 do curso foi mantida, mapeada para os Bolts (T1, T2, T4 em B1; T3 em B2; T5, T6, T7 em B3; T8, T9 em B4; T10 em B5). As diferenças documentadas continuam: o agrupamento por adjacência H3 em vez de DBSCAN sem aprovação, a coleção Landsat de nível 1, o processamento em massa local (ADR-009) e as ferramentas com os nomes reais. O detalhe está em `unit-of-work.md` e `design.md`.

## Comando de verificação da construção

Ainda não existe nenhum check executável, porque o projeto não tem código. A seleção do comando que verifica cada Unit fica adiada, e o primeiro ponto de verificação perguntará antes de verificar. O comando final deverá rodar a suíte offline (pytest com cobertura, Black e Ruff) e, para o walking skeleton, demonstrar o resultado real de ponta a ponta com a execução documentada sobre dados reais. Se a suíte de integração com dados reais não puder rodar em uma máquina, isso será dito na pergunta.
