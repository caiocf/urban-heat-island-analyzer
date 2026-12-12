# Dependências entre Units — Urban Heat Island Analyzer

## Sources

- [Q1] a [Q3]: respostas em `units-generation-questions.md`.
- `components.md` (dependências de componentes e posse de entidades), `decisions.md` (ADR-001 a ADR-010) e `unit-of-work.md`.

Este documento descreve só a topologia: quem pode depender de quem. Ele não recomenda uma ordem de implementação nem um caminho crítico. Essas escolhas pertencem a Delivery Planning.

## Grafo de dependências

Uma seta "A depende de B" significa que o código ou os testes de A precisam do código de B. Cada Unit é construído e testado numa cópia do projeto que contém o seu código, o dos Units dos quais depende e o projeto como está.

| Unit | Depende de | Motivo |
|---|---|---|
| U1 (`u1-skeleton-lst`) | nenhum | Contém a CLI mínima, o `RunContext` e a camada de integração, sem depender de outro Unit |
| U2 (`u2-land-cover`) | U1 | Usa o `RunContext`, a política de tentativas e a camada de integração MCP de U1, e a `AreaDefinition` |
| U3 (`u3-heat-islands`) | U1, U2 | Consome `LstRaster` (U1), `LandCoverLayer` (U2) e o `RunContext` (U1) |
| U4 (`u4-similarity`) | U1, U3 | Consome `HeatIsland` (U3) e usa o `RunContext` e a camada de integração (U1) |
| U5 (`u5-report-outputs`) | U1, U2, U3, U4 | Estende o `PipelineCli` e o `OutputWriter` de U1; o `PipelineCli` completo chama o `LandCoverProvider` (U2), então U2 é dependência direta e o teste de integração do pipeline completo precisa do código de U2; consome `HeatCell` e `HeatIsland` (U3) e o estado e os resultados de similaridade (U4) |

```mermaid
graph TD
  U1["U1 u1-skeleton-lst"]
  U2["U2 u2-land-cover"]
  U3["U3 u3-heat-islands"]
  U4["U4 u4-similarity"]
  U5["U5 u5-report-outputs"]
  U2 -->|"depende de"| U1
  U3 -->|"depende de"| U1
  U3 -->|"depende de"| U2
  U4 -->|"depende de"| U1
  U4 -->|"depende de"| U3
  U5 -->|"depende de"| U1
  U5 -->|"depende de"| U2
  U5 -->|"depende de"| U3
  U5 -->|"depende de"| U4
```

<!-- Text fallback: U1 não depende de nenhum Unit. U2 depende de U1. U3 depende de U1 e U2. U4 depende de U1 e U3. U5 depende de U1, U2, U3 e U4. Não há ciclos. -->

## Pontos de integração entre Units

| De | Para | O que atravessa a fronteira | Notas |
|---|---|---|---|
| U1 | U2, U3, U4, U5 | `RunContext` (configuração, política de tentativas, procedência, tempos, status das dependências), camada de integração MCP e `AreaDefinition` | Reutilizada, sem duplicar implementações |
| U1 | U2 | O sistema de coordenadas de destino, que é `LstRaster.crs`, junto com `AreaDefinition` | O `PipelineCli` entrega a U2 o `LstRaster.crs`, e U2 leva as geometrias do OpenStreetMap para esse sistema (`LandCoverLayer`). U2 não lê os pixels da LST |
| U1 | U3 | `LstRaster`, com a referência `pixel_grid_ref` para a grade de pixels local | A grade viaja por referência (ADR-002) |
| U2 | U3 | `LandCoverLayer` (polígonos, edificações e estado de completude) | Já no sistema de coordenadas dos dados térmicos |
| U3 | U4 | `HeatIsland` ordenadas, com identificadores estáveis | As 5 maiores seguem o ranking aprovado |
| U3 | U5 | `HeatCell` e `HeatIsland` | Base do mapa de calor H3, do GeoJSON das ilhas e das sugestões |
| U4 | U5 | `IslandEmbedding`, `SimilarMatch` e o estado da análise de similaridade (completa, incompleta com motivo ou não aplicável) | U5 consome o estado e não exige sucesso da similaridade para gerar saídas geoespaciais válidas (ADR-010) |
| U1 | U5 | `PipelineCli` e `OutputWriter` | U5 estende com novos passos e módulos, sem reescrever o que U1 entregou |

O contrato exato de cada fronteira (formato dos valores, erros e estados) é definido em Contract Design.

## Oportunidades de desenvolvimento em paralelo

**Em nível de Unit, a dependência é sequencial e a ordenação é única.** Com as arestas declaradas (U2 depende de U1, U3 de U1 e U2, U4 de U1 e U3, U5 de U1, U2, U3 e U4) o grafo forma uma cadeia: U1, U2, U3, U4, U5. Não há dois Units sem aresta entre eles, então não existe conjunto de Units que possa ser construído ao mesmo tempo, e o grafo não deixa escolher outra ordem entre Units.

**Em nível de tarefa, pode haver execução em paralelo dentro das restrições dos Units.** As tarefas do curso e as partes internas de cada Unit que não dependem uma da outra (por exemplo, T2 e T3 no curso, ou as regras do `MitigationAdvisor` e o `OutputWriter` dentro de U5) são oportunidades de execução em paralelo no nível de tarefa, listadas em `unit-of-work.md`. Delivery Planning decide a ordem das tarefas dentro de cada Unit e quais delas rodam em paralelo, sem violar as dependências entre Units acima.

## Primeiro Unit como fatia integrada (walking skeleton)

U1 é o primeiro Unit do grafo resolvido e a fatia mínima integrada: ele roda de ponta a ponta com dados reais sem os Units posteriores. Valida a área de interesse, escolhe a cena Landsat, calcula a LST e grava o PNG de temperatura e o resumo de execução, sem clustering, H3, embeddings nem uso do solo. Uma marcação apenas em `bolt-plan.md` não muda a ordem do grafo. A execução de ponta a ponta de U1 só pode ser declarada bem-sucedida depois de validar o acesso real aos dados Landsat (OQ1).

## Bloco de arestas (machine-readable)

```yaml
units:
  - name: u1-skeleton-lst
    kind: service
    depends_on: []
  - name: u2-land-cover
    kind: library
    depends_on: [u1-skeleton-lst]
  - name: u3-heat-islands
    kind: library
    depends_on: [u1-skeleton-lst, u2-land-cover]
  - name: u4-similarity
    kind: library
    depends_on: [u1-skeleton-lst, u3-heat-islands]
  - name: u5-report-outputs
    kind: service
    depends_on: [u1-skeleton-lst, u2-land-cover, u3-heat-islands, u4-similarity]
```

Este artefato descreve só a topologia. Ele não escolhe uma ordem de construção recomendada nem um caminho crítico: essas são decisões econômicas de Delivery Planning, que usa este grafo como entrada.
