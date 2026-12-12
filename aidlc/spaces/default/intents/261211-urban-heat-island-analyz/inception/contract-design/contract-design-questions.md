# Plano e Perguntas de Contract Design — Urban Heat Island Analyzer

Este estágio fixa o acordo em cada fronteira: o que atravessa, em que formato e o que acontece quando algo falha. Ele roda uma vez para todos os Units. Não escreve código e não acrescenta funcionalidade.

Fontes: `unit-of-work.md`, `unit-of-work-dependency.md` (com U5 dependendo diretamente de U2 e a ligação de `LstRaster.crs` para U2), `components.md`, `decisions.md` (ADR-001 a ADR-010), `requirements.md` e `design.md`.

## Fronteiras que o contrato vai cobrir (proposta)

A aplicação é um único pacote Python local, então as fronteiras entre Units são interfaces em processo, e não serviços de rede. Há também duas fronteiras com quem usa a CLI e uma com os servidores MCP.

| # | Provedor | Consumidor | O que atravessa | Mecanismo |
|---|---|---|---|---|
| C1 | U1 | U2 | `AreaDefinition` e o sistema de coordenadas de destino (`LstRaster.crs`) | Interface Python em processo |
| C2 | U1 | U3 | `LstRaster` com `pixel_grid_ref` | Interface Python em processo |
| C3 | U2 | U3 | `LandCoverLayer` (inclui `completeness_status`) | Interface Python em processo |
| C4 | U3 | U4 | `HeatIsland` ordenadas | Interface Python em processo |
| C5 | U3 | U5 | `HeatCell` e `HeatIsland` | Interface Python em processo |
| C6 | U4 | U5 | Resultado de similaridade com estado (completa, incompleta com motivo, não aplicável) | Interface Python em processo |
| C7 | U2 | U5 | Chamada do `PipelineCli` completo ao `LandCoverProvider` | Interface Python em processo |
| C8 | U1 | U2, U3, U4, U5 | `RunContext` e a porta de acesso às ferramentas | Interface Python em processo |
| C9 | Aplicação | Pessoa (externo) | Argumentos da CLI e categorias de código de saída | Linha de comando |
| C10 | Aplicação | Pessoa (externo) | Arquivos de saída: GeoJSON das ilhas, mapa de calor H3, PNG, relatório e resumo do corte | Arquivos GeoJSON, PNG e Markdown |
| C11 | Aplicação | Servidores MCP e fontes externas (externo) | Chamadas às ferramentas (nomes reais da matriz de `design.md`) | MCP por cliente próprio |

---

## Q1. [Arquitetura] Quem define e guarda os tipos que atravessam as fronteiras entre Units?

Os valores trocados (`LstRaster`, `LandCoverLayer`, `HeatIsland` e outros) precisam de um dono para que mudanças sejam combinadas. As dependências entre Units já vão sempre do consumidor para um Unit anterior.

A. O Unit que é dono do componente define os tipos das entidades que ele possui (como em `components.md`), e os consumidores os importam. Sem módulo compartilhado extra. Cada contrato tem como dono o Unit provedor. (Recomendada: acompanha a posse de entidades já aprovada e não cria um novo bloco.)

B. Um módulo de tipos compartilhados, de dono U1, com todos os tipos de fronteira. Os outros Units importam dele. Um lugar só, mas U1 passa a decidir tipos de Units posteriores.

X. Other (please specify)

[Answer]: A

Preserve the approved component and entity ownership.

Each provider Unit owns the types exposed through its
contracts. Consumer Units import and use these types.

Use explicit Python type annotations.

Avoid circular dependencies, duplicated entities and
unnecessary shared abstractions.

Preserve the single modular Python package and the
approved dependency graph.

Do not introduce REST APIs or independently deployed
services.

---

## Q2. [Arquitetura] Como uma fronteira informa um resultado esperado, como "similaridade incompleta", e uma falha inesperada?

U5 precisa receber o estado da similaridade de U4 sem que um erro derrube as saídas geoespaciais (ADR-010). Já uma falha de fonte em U1 ou U2 deve parar a etapa com mensagem que a nomeia.

A. Resultado esperado vai em um objeto de resultado com estado explícito (por exemplo, completa, incompleta com motivo, não aplicável), e falha inesperada vira exceção que nomeia a etapa. (Recomendada.)

B. Tudo por exceções, com U5 capturando a falha de U4. Mais simples no papel, mas mistura um estado esperado com um erro.

X. Other (please specify)

[Answer]: A

Use explicit result objects for expected execution outcomes.

The similarity contract must distinguish:

- Complete similarity analysis.
- Incomplete similarity analysis with an explicit reason.
- Similarity analysis not applicable.

Preserve ADR-010.

When Clay v1.5, geo-embedding-search or the compatible
global embedding database is unavailable:

- Preserve valid geospatial outputs.
- Report incomplete similarity analysis.
- Return the documented partial execution exit category.
- Never fabricate embeddings or similarity results.

Unexpected failures must identify the affected pipeline
stage and provide actionable error information.

Never expose credentials, tokens or sensitive configuration
values in exceptions, logs or reports.

Preserve the approved failure behavior for Landsat and
OpenStreetMap data retrieval.

---

## Q3. [Arquitetura] Os valores dos códigos de saída da CLI são fixados agora ou em Functional Design?

O ADR-010 aprovou que há um código de saída documentado e diferente de zero para execução parcial, com os valores definidos em Functional Design. O contrato público da CLI (C9) precisa ao menos das categorias.

A. Fixar só as categorias agora (sucesso, falha de uma etapa, uso ou área inválidos, execução parcial por similaridade incompleta) e deixar os números para Functional Design, como o ADR-010 diz. (Recomendada.)

B. Fixar já os números (por exemplo 0, 1, 2 e 3) neste contrato.

X. Other (please specify)

[Answer]: A

Define the following public CLI exit categories:

- Successful execution.
- Pipeline stage failure.
- Invalid CLI usage or invalid area of interest.
- Partial execution due to incomplete similarity analysis.

Successful execution must use exit code zero.

All failure and partial execution categories must use
documented non-zero exit codes.

The partial execution code must be distinguishable
from total execution failure.

Define the exact remaining numeric values during
Functional Design, according to ADR-010.

Document and test the final exit code contract.

---

## Q4. [Arquitetura] As saídas em arquivo levam um número de versão do formato?

O GeoJSON, o relatório e o resumo são lidos por pessoas e talvez por outros programas. Um campo de versão ajuda quem os consome a detectar mudanças de formato.

A. Sem campo de versão por enquanto. O formato muda junto com o pacote, e a mudança fica registrada no README e nos testes de contrato. (Recomendada: simples, sem funcionalidade nova.)

B. Incluir um campo `schema_version` nas saídas (nos GeoJSON e no cabeçalho do relatório e do resumo).

X. Other (please specify)

[Answer]: A

Do not introduce an explicit schema_version field in
this initial implementation.

Document the output formats in the README.

Define and validate output contracts through automated
tests.

Preserve the approved output formats:

- Heat island polygons in GeoJSON.
- H3-indexed heatmap in GeoJSON.
- Static PNG heatmap.
- Markdown summary report with mitigation suggestions.
- Walking skeleton execution summary.

Preserve the required metadata, coordinate reference
systems, provenance and execution status.

GeoJSON outputs must comply with the applicable
GeoJSON coordinate and geometry conventions.

Do not introduce additional output formats or
unnecessary versioning infrastructure.

---