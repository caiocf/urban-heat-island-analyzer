# Perguntas de Domain Design — Urban Heat Island Analyzer

Este estágio define os blocos de código (componentes) e a posse de cada entidade. Não define implantação nem tecnologias; isso vem depois. Os requisitos e as histórias aprovados são a fonte, e nada de funcionalidade nova entra. Responda com a letra da opção, ou com texto livre em X.

---

## Q1. [Arquitetura] Quão fino deve ser o corte em componentes?

O corte afeta quantos blocos existem, e cada bloco tem fronteira e testes próprios. Os dois cortes abaixo cobrem as mesmas nove histórias.

**Opção A, nove componentes, um por etapa do pipeline** (recomendada: acompanha as histórias US1.1 a US9.1, e as funções de cálculo ficam testáveis sem rede):
- `PipelineCli`: lê os argumentos, executa as etapas na ordem e define o código de saída.
- `AreaOfInterest`: valida a geometria e aplica a área padrão de Denver.
- `LandsatSceneSelector`: busca e escolhe a cena e recupera as bandas.
- `LstCalculator`: calcula a LST em graus Celsius.
- `LandCoverProvider`: recupera e prepara os dados do OpenStreetMap.
- `HeatIslandDetector`: agrega em H3, classifica a cobertura, detecta, agrupa e ordena as ilhas.
- `SimilaritySearch`: gera embeddings Clay v1.5 e busca padrões semelhantes.
- `OutputWriter`: grava os GeoJSON, o PNG e o relatório.
- `RunContext`: configuração, política de timeout e tentativas, procedência, tempos e log.

**Opção B, seis componentes, mais grossos:** `PipelineCli`, `Ingestion` (área, cena e OSM), `Analysis` (LST, H3, detecção), `SimilaritySearch`, `OutputWriter`, `RunContext`. Menos blocos, mas cada um reúne várias histórias e fica mais difícil de testar e de rastrear.

A. Opção A, nove componentes.
B. Opção B, seis componentes.
X. Other (please specify)

[Answer]: A

Use the nine components proposed in Option A.
Preserve separation of concerns, independent testing,
and traceability to the approved user stories.

---

## Q2. [Arquitetura] Como a CLI usa os servidores MCP preferidos?

Os requisitos dizem "preferir" os servidores MCP `geo-stac`, `geo-vector`, `geo-foundation-models` e `geo-embedding-search`. Esses servidores são ferramentas do ambiente de desenvolvimento assistido por IA. Um programa Python que roda sozinho na sua máquina só os usa se tiver um cliente MCP, o que é uma escolha de design a tomar agora. Qualquer escolha respeita a regra de nunca trocar o Clay v1.5 nem usar dados simulados.

A. Cada integração externa (STAC, Overpass, embeddings) fica atrás de uma interface do componente. A implementação preferida usa o servidor MCP, e para STAC e Overpass existe uma implementação alternativa com cliente direto, escolhida por configuração. Para embeddings não há alternativa além do Clay v1.5 e do servidor ou base compatíveis.
B. A CLI usa só clientes diretos (STAC e Overpass). Os servidores MCP servem apenas para explorar e validar as dependências durante o desenvolvimento (OQ1 e OQ2). Os embeddings dependem do que a validação de OQ2 mostrar.
C. A CLI usa só os servidores MCP, sem cliente direto.
X. Other (please specify)

[Answer]: A

Prefer MCP integration at application runtime through
a dedicated MCP client, independent of the Kiro IDE.

Follow the AWS Skill Builder GeoAI course architecture
using the eight configured MCP servers:

- geo-stac
- geo-vector
- geo-raster
- geo-ops
- geo-index
- geo-query
- geo-foundation-models
- geo-embedding-search

Validate actual tool names, schemas and capabilities.

Allow direct STAC and Overpass integrations only as
explicitly configured alternatives.

Preserve Clay v1.5 and require a compatible global
embedding database.

Do not silently use simulated data, placeholder
embeddings or alternative foundation models.

---

## Q3. [Arquitetura] Onde ficam configuração, procedência, tempos e política de tentativas?

Estes itens valem para todas as etapas (US9.1). Um bloco comum evita repetição, mas todos os outros componentes passam a depender dele.

A. Um componente `RunContext` compartilhado, que as outras etapas recebem como parâmetro (sem estado global).
B. Cada componente cuida da sua própria configuração, procedência e tempos, e o `PipelineCli` só reúne os resultados no fim.
X. Other (please specify)

[Answer]: A

Use a shared RunContext passed explicitly to components.

Centralize configuration, timeouts, retries, execution
metrics, logging and data provenance.

Avoid global mutable state.

---

## Q4. [Arquitetura] Onde ficam as regras das sugestões de mitigação?

O relatório precisa de ao menos uma sugestão por ilha, baseada na cobertura do solo, sem prometer redução de temperatura (AC8.1.3).

A. Em um componente próprio `MitigationAdvisor`, com uma tabela de regras testável sem entrada e saída de arquivos.
B. Dentro do `OutputWriter`, como parte de montar o relatório (mais simples, um bloco a menos).
X. Other (please specify)

[Answer]: A

Create a dedicated MitigationAdvisor component.

Keep mitigation rules independent of report generation
and file operations.

Provide deterministic, testable recommendations based
on dominant land cover types.

Do not claim unverified temperature reductions.

---
