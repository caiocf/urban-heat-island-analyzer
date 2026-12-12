# Units de Trabalho — Urban Heat Island Analyzer

## Sources

- [Q1] Cinco Units por fatia do pipeline, com U1 como walking skeleton. Validação do acesso real ao Landsat em U1, do OpenStreetMap em U2 e do Clay v1.5 e da base global em U4. U5 consome o estado da similaridade de U4 e não exige sucesso dela para gerar saídas geoespaciais válidas.
- [Q2] Um único pacote Python modular, uma só CLI, um único processo, sem serviços separados. Os Units são fronteiras de construção e de teste. Os servidores MCP externos podem rodar como subprocessos gerenciados pela camada de integração MCP aprovada.
- [Q3] Tipos: U1 e U5 `service`, U2, U3 e U4 `library`.
- [course] Decomposição de tarefas T1 a T10 e estratégia de testes baseados em propriedades (Hypothesis) do curso, incluídas por pedido da pessoa e preservadas nas seções abaixo.
- Componentes e decisões aprovados em `components.md`, `decisions.md` (ADR-001 a ADR-010) e `design.md`. Requisitos em `requirements.md`, histórias em `stories.md` e práticas da equipe em `team-practices.md`.

## Visão geral

A aplicação é uma única CLI Python local. Os cinco Units são fronteiras de construção e de teste dentro do mesmo pacote, e não aplicações implantáveis separadas. A classificação `service` é só uma classificação de construção e de documentação do AI-DLC: U1 e U5 são o desenvolvimento incremental da mesma CLI, e não dois serviços. A arquitetura híbrida (ADR-009) e o comportamento de execução parcial (ADR-010) continuam valendo, e nada de funcionalidade nova entra.

| Unit ID | Directory | Nome | Kind | Complexidade |
|---|---|---|---|---|
| U1 | u1-skeleton-lst | Walking skeleton e Temperatura da Superfície Terrestre | service | L |
| U2 | u2-land-cover | Uso do solo e integração com OpenStreetMap | library | M |
| U3 | u3-heat-islands | Agregação H3 e detecção de ilhas de calor | library | L |
| U4 | u4-similarity | Embeddings geoespaciais e similaridade global | library | L |
| U5 | u5-report-outputs | Relatório, sugestões de mitigação e saídas finais | service | M |

## Unit U1 — u1-skeleton-lst

- **Descrição:** o primeiro corte de ponta a ponta com dados reais. Valida a área de interesse, escolhe a cena Landsat, calcula a LST e grava o PNG de temperatura e o resumo de execução.
- **Fronteiras:** entra a área de interesse (CLI ou padrão de Denver) e a cena real do Landsat. Sai a LST em graus Celsius (`LstRaster` com `pixel_grid_ref`), o PNG de temperatura e o resumo de execução (`ExecutionSummary`). Não inclui uso do solo, H3, embeddings nem relatório final.
- **Componentes:** `PipelineCli` (entrada única da CLI, com as etapas do corte), `RunContext` (com a política de timeout e tentativas, os segredos e a camada de integração MCP e de leitura direta de GeoTIFF), `AreaOfInterest`, `LandsatSceneSelector`, `LstCalculator` e o `OutputWriter` do corte (PNG e resumo).
- **Histórias:** US1.1, US2.1, US3.1 e a parte base de US9.1 (política de tentativas e timeouts, `.env`, procedência, tempos e escrita atômica).
- **Responsabilidades:** definir a CLI e o `RunContext` que os demais Units reutilizam; entregar o corte com a área pequena de até 0,05 grau por 0,05 grau; no caso sem pixel válido, gravar o resumo com estatísticas indisponíveis, sem valores inventados, e terminar com código diferente de zero.
- **Modelo de implantação:** incorporado ao pacote único e executado pela CLI local; não é um serviço separado.
- **Complexidade:** L.
- **Tipo:** `service`.
- **Notas e restrições:** a LST usa Landsat de nível 1 e o mono-window aprovado, com cálculo local (ADR-009). A leitura de pixels autenticados usa a leitura direta de GeoTIFF configurada com credenciais do `.env` (ADR-008). O Unit só pode declarar a execução de ponta a ponta bem-sucedida depois de validar o acesso real aos dados Landsat (OQ1); sem isso, o corte fica bloqueado e nenhum dado é simulado.

## Unit U2 — u2-land-cover

- **Descrição:** recupera e prepara os dados de uso do solo e as edificações do OpenStreetMap.
- **Fronteiras:** entram a área de interesse, o `RunContext` e o sistema de coordenadas de destino, que é `LstRaster.crs` (de U1, entregue a U2 pelo `PipelineCli`). Sai a `LandCoverLayer` (polígonos, edificações, consulta, data, registro por parte e estado de completude), já nesse sistema de coordenadas. U2 não lê os pixels da LST. Não classifica a cobertura por célula H3 (isso é de U3).
- **Componentes:** `LandCoverProvider`.
- **Histórias:** US4.1.
- **Responsabilidades:** pedidos limitados por parte e por camada, sem descartar dados em silêncio, com contagem por parte e deduplicação na borda (ADR-004); alternativa direta de Overpass só por configuração; falha com mensagem que nomeia a etapa quando a fonte falha.
- **Modelo de implantação:** módulos incorporados ao pacote único, chamados pela CLI.
- **Complexidade:** M.
- **Tipo:** `library`.
- **Notas e restrições:** deve validar a recuperação real de dados do OpenStreetMap antes de declarar a etapa concluída: contagens por camada, estabilidade da fonte e tamanho das partes (ADR-004). Reutiliza o `RunContext` e a camada de integração de U1 e não cria um cliente MCP novo.

## Unit U3 — u3-heat-islands

- **Descrição:** agrega a LST em células H3 de resolução 9, classifica a cobertura de cada célula e detecta, agrupa e ordena as ilhas de calor.
- **Fronteiras:** entram `LstRaster` (de U1) e `LandCoverLayer` (de U2). Saem as `HeatCell` e as `HeatIsland` ordenadas, com identificadores estáveis. Não gera arquivos de saída nem sugestões.
- **Componentes:** `HeatIslandDetector`.
- **Histórias:** US5.1.
- **Responsabilidades:** agregação H3, limiar de média mais 2 desvios, cobertura dominante pela maior área com `unclassified` e `building`, grupos por adjacência a distância 1 na grade H3 (não DBSCAN), ranking determinístico, casos de menos de 30 células válidas, desvio zero e nenhuma célula quente.
- **Modelo de implantação:** módulos incorporados ao pacote único, chamados pela CLI.
- **Complexidade:** L.
- **Tipo:** `library`.
- **Notas e restrições:** o cálculo em massa roda localmente (ADR-009). A agregação H3 exige coordenadas geográficas WGS84 válidas (latitude e longitude), e o raster de LST e as geometrias chegam em um sistema projetado; por isso as coordenadas dos pixels e das geometrias precisam ser convertidas para WGS84 antes de indexar em H3. A posse dessa conversão (em U3 ou numa função compartilhada) é finalizada em Functional Design. A conferência por amostra com `geo-index` é só de desenvolvimento. Não depende de rede nem de pré-requisito técnico externo.

## Unit U4 — u4-similarity

- **Descrição:** gera embeddings Clay v1.5 das maiores ilhas e busca padrões urbanos semelhantes (com `geo-foundation-models` e `geo-embedding-search`), e expõe o estado da análise de similaridade.
- **Fronteiras:** entram as ilhas ordenadas de U3 e o `RunContext`. Saem os `IslandEmbedding`, os `SimilarMatch` e um estado da análise de similaridade (completa, incompleta com o motivo, ou não aplicável). Não grava arquivos.
- **Componentes:** `SimilaritySearch`.
- **Histórias:** US7.1.
- **Responsabilidades:** validar a compatibilidade e a disponibilidade do modelo e da base antes do uso; embeddings das 5 maiores ilhas e as 3 melhores correspondências; nunca afirmar busca global sem base global compatível verificada (ADR-007); em falha de dependência, devolver o estado incompleto com o motivo, sem fabricar embeddings nem resultados (ADR-010).
- **Modelo de implantação:** módulos incorporados ao pacote único, chamados pela CLI. Os servidores MCP de embeddings rodam como subprocessos gerenciados pela camada de integração.
- **Complexidade:** L.
- **Tipo:** `library`.
- **Notas e restrições:** deve validar o Clay v1.5 em `geo-foundation-models`, o servidor `geo-embedding-search` e a base global de embeddings compatível (OQ2) antes de declarar a etapa concluída. O sucesso da similaridade não é condição para as saídas geoespaciais válidas de U5.

## Unit U5 — u5-report-outputs

- **Descrição:** completa a CLI com o pipeline inteiro e grava as saídas finais: GeoJSON das ilhas, mapa de calor H3, PNG final e relatório com sugestões de mitigação.
- **Fronteiras:** entram `HeatCell` e `HeatIsland` (de U3), o estado e os resultados de similaridade (de U4), o `RunContext` e, pela chamada do `PipelineCli` completo ao `LandCoverProvider`, o código de U2. Saem os GeoJSON, o PNG e o relatório. Não recalcula o que U1 a U4 já produzem.
- **Componentes:** `OutputWriter` (saídas finais), `MitigationAdvisor` e `PipelineCli` (pipeline completo).
- **Histórias:** US6.1, US8.1 e a parte final de US9.1 (reprodutibilidade, relatório com procedência e tempos, qualidade de código e comportamento com dependência indisponível), além da parte de relatório e código de saída de US7.1.
- **Responsabilidades:** gravar as saídas de forma atômica; o relatório com data de referência, janelas, procedência, métrica, base, tempos e política efetiva; uma sugestão de mitigação por ilha pelas regras determinísticas, sem afirmar redução de temperatura; os casos sem ilhas e de limiar não confiável; quando a similaridade vem incompleta, preservar todas as saídas geoespaciais, marcar a seção como incompleta e terminar com o código de execução parcial.
- **Modelo de implantação:** incorporado ao pacote único e executado pela mesma CLI de U1. U1 e U5 são o desenvolvimento incremental da mesma aplicação.
- **Complexidade:** M.
- **Tipo:** `service`.
- **Notas e restrições:** deve consumir o estado da similaridade de U4, e o sucesso dela não é condição obrigatória para gerar saídas geoespaciais válidas. Não duplica as implementações de U1: estende o `PipelineCli` e o `OutputWriter` com novos passos e módulos, reutilizando o `RunContext` e a camada de integração MCP de U1. O `PipelineCli` completo chama o `LandCoverProvider`, por isso U5 depende diretamente de U2, além de U1, U3 e U4. Nunca fabrica embeddings, temperaturas nem resultados de similaridade.

## Pré-requisitos técnicos de validação por Unit

| Unit | Validação exigida antes de declarar a etapa concluída | Referência |
|---|---|---|
| U1 | Acesso real aos pixels Landsat de nível 1, com credenciais, antes de afirmar execução de ponta a ponta bem-sucedida | OQ1, ADR-008 |
| U2 | Recuperação real de dados do OpenStreetMap: contagens por camada, estabilidade, tamanho das partes | ADR-004 |
| U4 | Clay v1.5 em `geo-foundation-models` (identificador do modelo, aceitação de Landsat), o servidor `geo-embedding-search` (funcionamento e armazenamento de vetores) e a base global de embeddings compatível | OQ2, ADR-007 |

A disponibilidade do Clay v1.5 e de uma base global de embeddings compatível não está validada e não é afirmada.

## Referências do curso AWS Skill Builder preservadas

### Decomposição de tarefas do curso (Task Decomposition)

A tabela abaixo é a sequência original do curso, fornecida pela pessoa. T7 é descrito de forma genérica para comportar o agrupamento por adjacência H3 aprovado.

| Task | Descrição | Dependências |
|---|---|---|
| T1 | Define AOI input schema and validation | Nenhuma |
| T2 | Implement STAC search for thermal scenes | T1 |
| T3 | Implement vector query for land use and buildings | T1 |
| T4 | Compute LST from thermal bands | T2 |
| T5 | Aggregate temperature values to H3 grid | T4 |
| T6 | Spatial join LST and land cover | T3, T5 |
| T7 | Detect and cluster heat islands | T6 |
| T8 | Generate embeddings for top clusters | T7 |
| T9 | Search for global similar patterns | T8 |
| T10 | Generate output report and heatmap | T7, T9 |

### Mapeamento das tarefas do curso para os Units

| Unit | Tarefas do curso |
|---|---|
| U1 | T1, T2, T4 e a geração inicial de saídas |
| U2 | T3 |
| U3 | T5, T6, T7 |
| U4 | T8, T9 |
| U5 | T10 e a integração final da CLI |

A estratégia aprovada de walking skeleton primeiro é preservada: U1 é o primeiro marco de entrega.

### Diferenças entre a sequência do curso e a arquitetura aprovada

| Tarefa do curso | Diferença na arquitetura aprovada |
|---|---|
| T2 | Coleção `landsat-c2l1` (DN de nível 1), por `stac_search_multi`, e não `landsat-c2-l2-st` com `stac_search` |
| T3 | `vector_features` com filtro por camada, em pedidos limitados e sem perda silenciosa (ADR-004), e não `vector_query` |
| T4 | Mono-window completo com NDVI e emissividade, calculado localmente (ADR-009), e não uma expressão única de `band_math` |
| T5 | Agregação H3 em massa local, com `index_cell` só como conferência por amostra |
| T6 | Classificação de cobertura por célula pela maior área, calculada localmente, e não `spatial_join` por MCP |
| T7 | Grupos por adjacência a distância 1 na grade H3 e não DBSCAN por `geo-query` (FR5.4, FR5.7) |
| T8 e T9 | `embed_tile` e `search_embeddings` (o curso chama `search_similar`), condicionados à validação de Clay v1.5 e da base global; sem busca global afirmada sem verificação |
| T10 | Saídas aprovadas (GeoJSON, mapa de calor H3, PNG e relatório com mitigação) e comportamento de execução parcial (ADR-010) |

### Tarefas que podem ser independentes em um nível de tarefa

Esta é uma observação para Delivery Planning e para o planejamento de Code Generation, e não uma ordem. No curso, T2 e T3 dependem só de T1 e são independentes entre si. Aqui T3 está em U2, e U2 depende de U1 porque o `RunContext` e a camada de integração moram em U1 (decidido em [Q1] e [Q2]). Por isso o grafo de Units não permite U1 e U2 em paralelo. Em nível de Unit a dependência é sequencial e a ordem é única (U1, U2, U3, U4, U5), como mostra `unit-of-work-dependency.md`. O paralelismo possível está em nível de tarefa, dentro das restrições dos Units: dentro de U5, as regras do `MitigationAdvisor` não dependem de arquivos e podem ser escritas e testadas à parte do `OutputWriter`; dentro de U1, a parte de CLI e `RunContext` pode andar junto com a de `AreaOfInterest` e com o cálculo da LST sobre fixtures. Delivery Planning decide a ordem e o paralelismo das tarefas dentro de cada Unit, sem alterar a ordem entre Units.

### Arquivo `tasks.md`

Um `tasks.md` consolidado será gerado no estágio de planejamento adequado (Delivery Planning e planejamento de Code Generation), e não neste estágio. Ele conterá identificadores de tarefa, descrições, Units e componentes responsáveis, rastreabilidade para requisitos e histórias, dependências, oportunidades sequenciais e paralelas, pré-requisitos técnicos de validação, critérios de aceitação, tarefas de teste automatizado e o estado de conclusão. Nenhuma tarefa de implementação será marcada como concluída antes da implementação e da validação reais, e os artefatos nativos do AI-DLC permanecem.

### Testes baseados em propriedades (Property-Based Testing)

O curso usa o Hypothesis. A estratégia de testes aprovada (test-after, 80% de cobertura de linhas em `src/`) é mantida, com pytest para testes automatizados, Hypothesis para propriedades, pytest-cov para cobertura, Black para formatação e Ruff para lint. As propriedades abaixo entram nos estágios de construção e de planejamento de Code Generation. Os testes usam as funções reais da aplicação, entradas sintéticas só em teste e nunca dados sintéticos no lugar de dados reais em uma execução.

| Propriedade | Verificação | Unit responsável |
|---|---|---|
| 1 Ida e volta do índice H3 | Para coordenadas válidas e a resolução 9 (e a faixa suportada, se a função a suportar): coordenada, célula, centro da célula, célula reconstruída igual à original | U3 |
| 2 Ida e volta de CRS | Para coordenadas válidas no domínio UTM suportado: EPSG:4326 para UTM e de volta, dentro da tolerância de 1e-8 grau, com a ordem de eixos preservada | U1, U2 e U3 como candidatos, conforme a posse real das funções (ver nota) |
| 3 Faixa válida do NDVI | Para reflectâncias NIR e RED finitas, não negativas e com denominador positivo: NDVI entre -1,0 e 1,0, testando a implementação real; denominador zero, pixel inválido e dado ausente tratados conforme os requisitos | U1 |
| 4 Cardinalidade da junção espacial | Para junção interna por pares: nunca mais pares que o produto dos tamanhos das entradas, e zero pares sem correspondência espacial. Como a aplicação usa classificação local por célula e não uma junção explícita, testa-se o invariante equivalente: pares (célula, polígono) com interseção não passam de células vezes polígonos, a área por classe numa célula não passa da área da célula e uma célula sem polígono fica `unclassified`, sem introduzir uma operação de junção desnecessária | U3 |

Nota sobre a propriedade 2: o curso indica U1 e U3. No desenho aprovado, a reprojeção das geometrias do OpenStreetMap para o sistema de coordenadas dos dados térmicos pertence ao `LandCoverProvider` (U2), e a do raster e da área de interesse pertence a U1. A agregação H3 em U3 exige coordenadas geográficas WGS84 válidas (latitude e longitude), e o raster de LST e as geometrias estão em um sistema projetado; portanto, alguma conversão para WGS84 ocorre antes de indexar em H3, e U3 é candidato a conter ou a chamar essa conversão. A propriedade 2 vale para toda função de transformação de coordenadas onde ela existir (U1, U2 e, se for o caso, U3). A posse final dessas funções entre os componentes e os Units é decidida em Functional Design.

Configuração do Hypothesis: 100 exemplos gerados por propriedade no perfil inicial, e um perfil estendido de até 1.000; o encolhimento (shrinking) do Hypothesis simplifica exemplos que falham; os testes são determinísticos quando prático, reproduzíveis quando uma falha ocorre e independentes de serviços de rede sempre que possível. Testes baseados em propriedades não substituem os testes de integração com dependências externas reais.
