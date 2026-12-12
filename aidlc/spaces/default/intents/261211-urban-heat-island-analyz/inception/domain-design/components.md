# Componentes — Urban Heat Island Analyzer

## Sources

- [Q1] Dez componentes: os nove da opção A, mais o `MitigationAdvisor` pedido em [Q4]. Separação de responsabilidades, testes independentes e rastreabilidade para as histórias.
- [Q2] Integrações externas atrás de interfaces, com cliente MCP próprio da aplicação em execução, independente do Kiro IDE. STAC e Overpass podem ter alternativa direta configurada. Para embeddings valem Clay v1.5 e uma base global compatível, sem alternativa.
- [Q3] `RunContext` compartilhado e passado de forma explícita, sem estado global mutável.
- [Q4] `MitigationAdvisor` próprio, com regras determinísticas e testáveis, sem afirmar redução de temperatura.
- [feedback] Decisões da pessoa sobre o comportamento do skeleton sem pixel válido (R-09), sobre os ADRs 004, 007, 008 e 009, sobre o comportamento de OQ5 (execução parcial) e sobre o documento complementar `design.md`.
- Requisitos aprovados em `requirements.md`, histórias em `stories.md` e práticas da equipe em `team-practices.md`.

O documento complementar `design.md` traz o fluxo de dados, as duas matrizes de uso das ferramentas MCP (a original do curso e a da versão instalada) e o diagrama da arquitetura proposta.

## Resumo da arquitetura

A aplicação é uma única CLI Python local, modular. Não há serviços separados, filas nem infraestrutura. O `PipelineCli` é o único que chama os componentes de etapa, na ordem do pipeline, e passa os resultados entre eles como valores. Cada componente de etapa depende apenas do `RunContext`. Isso mantém o grafo de dependências sem ciclos e cada etapa testável sozinha, com respostas externas gravadas.

## Catálogo (fonte de verdade)

```yaml
components:
  - name: PipelineCli
    summary: Lê os argumentos, executa as etapas na ordem do pipeline e define o código de saída.
    behaviour: >
      Resolve a configuração e cria o RunContext. Chama as etapas na ordem AreaOfInterest,
      LandsatSceneSelector, LstCalculator, LandCoverProvider, HeatIslandDetector,
      SimilaritySearch, MitigationAdvisor e OutputWriter, passando os resultados como valores.
      Quando uma etapa falha, termina com código diferente de zero e uma mensagem que nomeia a etapa.
      Quando só a análise de similaridade fica incompleta porque uma dependência de embeddings falhou
      (ADR-010), mantém todas as saídas geoespaciais já geradas e termina com o código de saída
      documentado para execução parcial, distinto do de falha total.
      No primeiro corte (walking skeleton) executa AreaOfInterest, LandsatSceneSelector, LstCalculator
      e OutputWriter, e entrega ao OutputWriter a LST e o RunContext para gravar o PNG de temperatura
      e o resumo de execução. Quando o corte não encontra nenhum pixel válido, o resumo é gravado com
      as estatísticas indisponíveis e o PipelineCli termina com código diferente de zero.
    responsibilities:
      - Interpretar os argumentos e a configuração da CLI.
      - Decidir a ordem das etapas e quais etapas o corte atual executa.
      - Converter falhas de etapa e a ausência de pixel válido no corte em mensagem e código de saída.
    depends_on:
      - component: RunContext
        interaction: Cria e passa o contexto de execução a todas as etapas.
        style: sync
      - component: AreaOfInterest
        interaction: Obtém a área de interesse validada.
        style: sync
      - component: LandsatSceneSelector
        interaction: Obtém a cena Landsat escolhida e seus dados.
        style: sync
      - component: LstCalculator
        interaction: Obtém a LST em graus Celsius.
        style: sync
      - component: LandCoverProvider
        interaction: Obtém os dados de uso do solo e edificações.
        style: sync
      - component: HeatIslandDetector
        interaction: Obtém as células H3, a cobertura por célula e as ilhas de calor.
        style: sync
      - component: SimilaritySearch
        interaction: Obtém embeddings e correspondências semelhantes.
        style: sync
      - component: MitigationAdvisor
        interaction: Obtém as sugestões de mitigação por ilha.
        style: sync
      - component: OutputWriter
        interaction: Entrega os dados finais para gravação dos arquivos.
        style: sync
    dependents: []
    external_dependencies: []
    entities: []

  - name: AreaOfInterest
    summary: Valida a geometria e aplica a área padrão de Denver.
    behaviour: >
      Aceita bounding box ou GeoJSON arbitrário. Sem área informada, usa Denver com
      [-105.1, 39.6, -104.7, 39.9]. Rejeita geometria inválida, vazia ou fora do intervalo de
      coordenadas, com mensagem que diz o campo e o motivo. Não faz acesso à rede.
    responsibilities:
      - Resolver a área de interesse da CLI ou da configuração.
      - Validar a geometria e as coordenadas.
    depends_on:
      - component: RunContext
        interaction: Lê a configuração da área e registra a procedência.
        style: sync
    dependents:
      - component: PipelineCli
        interaction: Pede a área validada no início do pipeline.
    external_dependencies: []
    entities:
      - name: AreaDefinition
        identifier: area_id
        attributes: [area_id, geometry, bbox, origin]

  - name: LandsatSceneSelector
    summary: Busca e escolhe de forma determinística a cena Landsat 8/9 e recupera seus metadados.
    behaviour: >
      Define a data de referência (data de execução em UTC ou a informada), busca na janela
      inicial de 16 dias e, sem cena elegível, na janela de 30 dias. Elegível é cena com nuvens
      abaixo de 20% que cobre toda a área. Escolhe pela aquisição mais recente, depois menor
      nuvem, depois menor identificador. Valida coleção, bandas e coeficientes antes de seguir.
      Falha com erro que informa área, datas e limite quando nada serve. Não usa dados simulados.
    responsibilities:
      - Descobrir cenas e aplicar as regras de elegibilidade e desempate.
      - Registrar data de referência, janelas e janela que forneceu a cena.
      - Validar a disponibilidade da coleção, das bandas e dos coeficientes de calibração.
    depends_on:
      - component: RunContext
        interaction: Usa a porta de acesso às ferramentas, a política de tentativas e o registro de procedência.
        style: sync
    dependents:
      - component: PipelineCli
        interaction: Pede a cena escolhida depois da área de interesse.
    external_dependencies:
      - name: Servidor MCP geo-stac (stac_search_multi, list_collections)
        kind: third-party-api
        purpose: Descobrir coleções e cenas Landsat nos catálogos STAC.
      - name: Catálogo USGS Landsat (coleção landsat-c2l1) e seus ativos
        kind: object-store
        purpose: Fonte das bandas em DN de nível 1 e do arquivo de calibração MTL.
    entities:
      - name: SceneSelection
        identifier: scene_id
        attributes: [scene_id, platform, collection, provider, acquired_at, cloud_cover, reference_date, initial_window, fallback_window, selected_window, asset_hrefs, calibration_ref]
        references:
          - entity: AreaDefinition
            owned_by: AreaOfInterest
            relationship: cada seleção de cena vale para uma área de interesse

  - name: LstCalculator
    summary: Calcula a Temperatura da Superfície Terrestre em graus Celsius com o mono-window.
    behaviour: >
      Lê as janelas de pixels das bandas necessárias por uma porta de leitura de raster, converte
      DN em radiância e temperatura de brilho, calcula NDVI e emissividade, aplica a correção
      mono-window e entrega Celsius com pelo menos uma casa decimal. Mascara fill, nuvem, sombra,
      cirro e sem dado pela banda de qualidade. Preserva resolução, sistema de coordenadas e
      metadados. Não recalibra produto que já é LST. Grava a grade de pixels de LST como um raster
      local da execução e a entrega por referência (pixel_grid_ref), para que as etapas seguintes a
      leiam. Sem nenhum pixel válido, entrega a contagem zero e as estatísticas como indisponíveis,
      sem preencher valores. A matemática roda localmente sobre os pixels, com fixtures
      determinísticas em teste (depende de ADR-009 e, para ativos autenticados, de ADR-008).
    responsibilities:
      - Ler as janelas de pixels pela porta de leitura de raster (servidor MCP, ou leitura direta de GeoTIFF configurada).
      - Calcular a LST, aplicar a máscara de qualidade e gravar a grade local.
      - Informar contagem de pixels válidos e estatísticas mínima, média e máxima, ou a indisponibilidade delas.
    depends_on:
      - component: RunContext
        interaction: Usa a porta de leitura de raster, as credenciais, a política de tentativas e o registro de tempos.
        style: sync
    dependents:
      - component: PipelineCli
        interaction: Pede a LST depois da escolha da cena.
    external_dependencies:
      - name: Servidor MCP geo-raster (read_window)
        kind: third-party-api
        purpose: Ler apenas as janelas de pixels de cada banda, quando o ativo for acessível.
      - name: Leitura direta de GeoTIFF (alternativa configurada, ADR-008)
        kind: other
        purpose: Ler ativos Landsat autenticados com credenciais do .env.
      - name: Ativos Landsat (GeoTIFF)
        kind: object-store
        purpose: Origem dos pixels em DN.
    entities:
      - name: LstRaster
        identifier: lst_id
        attributes: [lst_id, pixel_grid_ref, crs, resolution, unit, nodata_value, valid_pixel_count, lst_min, lst_mean, lst_max, statistics_available, mask_summary]
        references:
          - entity: SceneSelection
            owned_by: LandsatSceneSelector
            relationship: cada LST vem de uma cena

  - name: LandCoverProvider
    summary: Recupera e prepara os dados de uso do solo e as edificações do OpenStreetMap.
    behaviour: >
      Recupera polígonos de uso do solo e pegadas de edificações da área, recorta pela área de
      interesse e os leva ao sistema de coordenadas dos dados térmicos. Registra consulta e data da
      extração. Divide a área em partes menores e usa filtro de camadas para respeitar o limite de
      feições do servidor (ADR-004, sujeito à validação real da fonte). Nunca descarta dados em
      silêncio: cada parte só conta como completa quando o servidor responde sem erro de limite; uma
      parte recusada é dividida de novo, e uma que não puder ser recuperada faz a etapa falhar nomeando
      a parte. O limite de feições não é aumentado para esconder um corte. Registra a contagem de
      feições por parte e por camada e remove duplicatas de feições que cruzam a borda das partes.
      Falha com mensagem que nomeia a etapa quando a fonte está indisponível, sem dados simulados. A
      reprojeção e a validação de geometrias em execução rodam localmente (ADR-009).
    responsibilities:
      - Recuperar polígonos e edificações por uma porta de dados vetoriais, em pedidos limitados e filtrados por camada.
      - Verificar e registrar a completude de cada parte, sem truncar dados em silêncio.
      - Preparar as geometrias para a sobreposição.
      - Registrar a procedência dos dados.
    depends_on:
      - component: RunContext
        interaction: Usa a porta de dados vetoriais, a política de tentativas e o registro de procedência.
        style: sync
    dependents:
      - component: PipelineCli
        interaction: Pede os dados de uso do solo para a classificação por célula.
    external_dependencies:
      - name: Servidor MCP geo-vector (vector_features)
        kind: third-party-api
        purpose: Recuperar feições OpenStreetMap, com limite de área e de número de feições.
      - name: Overpass API (alternativa direta configurada)
        kind: third-party-api
        purpose: Recuperar feições quando a pessoa configurar o cliente direto.
      - name: Servidor MCP geo-ops (transform_crs, validate_geometry)
        kind: third-party-api
        purpose: Conferência de amostras em desenvolvimento; a reprojeção e a validação em execução rodam localmente.
    entities:
      - name: LandCoverLayer
        identifier: layer_id
        attributes: [layer_id, land_use_polygons, building_footprints, query, extracted_at, tile_log, completeness_status, source_notes]
        references:
          - entity: AreaDefinition
            owned_by: AreaOfInterest
            relationship: cada camada de uso do solo vale para uma área de interesse

  - name: HeatIslandDetector
    summary: Agrega em H3, classifica a cobertura por célula, detecta, agrupa e ordena as ilhas de calor.
    behaviour: >
      Lê os pixels da LST pela referência pixel_grid_ref de LstRaster e os agrega em células H3 de
      resolução 9, calcula média e desvio padrão e marca como quentes as células acima da média mais 2
      desvios. Classifica a cobertura dominante de cada célula pela maior área, com desempate
      alfabético, classe unclassified para a área sem polígono e edificação contada uma só vez como
      building. Agrupa células quentes a distância 1 na grade H3 (adjacência aprovada, não DBSCAN).
      Ordena por área em km2 arredondada a 6 casas, depois LST média, depois identificador
      HI-indice-h3. Com menos de 30 células válidas ou desvio zero, não aplica o limiar. Com nenhuma
      célula quente, resulta em zero ilhas. O cálculo em massa roda localmente e é determinístico
      (depende de ADR-009).
    responsibilities:
      - Agregar a LST em células H3 e excluir células sem pixel válido, informando a contagem.
      - Classificar a cobertura dominante de cada célula.
      - Detectar, agrupar, ordenar e identificar as ilhas de calor.
    depends_on:
      - component: RunContext
        interaction: Registra tempos e contagens e a procedência.
        style: sync
    dependents:
      - component: PipelineCli
        interaction: Pede as células e as ilhas depois da LST e do uso do solo.
    external_dependencies:
      - name: Servidor MCP geo-index (index_cell)
        kind: third-party-api
        purpose: Conferir amostras de índices H3 em validação; não é usado pixel a pixel na execução.
    entities:
      - name: HeatCell
        identifier: h3_index
        attributes: [h3_index, lst_mean, valid_pixel_count, dominant_cover, is_hot]
        references:
          - entity: LstRaster
            owned_by: LstCalculator
            relationship: cada célula agrega pixels de uma LST
          - entity: LandCoverLayer
            owned_by: LandCoverProvider
            relationship: cada célula é classificada com uma camada de uso do solo
      - name: HeatIsland
        identifier: island_id
        attributes: [island_id, rank, cell_count, area_km2, lst_mean, lst_max, dominant_cover, centroid, cell_indexes]

  - name: SimilaritySearch
    summary: Gera embeddings Clay v1.5 das maiores ilhas e busca padrões urbanos semelhantes.
    behaviour: >
      Valida antes de usar: versão Clay v1.5, dimensão do vetor, sensor e resolução de entrada,
      período dos dados e se a base é global. Gera embeddings das 5 maiores ilhas e devolve as 3
      melhores correspondências de cada uma, com localização, pontuação e metadados. A métrica é a
      da base. Não afirma busca de similaridade global enquanto não houver uma base global compatível
      verificada, e uma consulta de embeddings por localização nunca conta como busca global sem essa
      verificação (ADR-007). Se o modelo, a base ou o servidor estiverem indisponíveis, documenta a
      limitação e devolve a análise de similaridade como incompleta, com o motivo; nunca fabrica
      embeddings nem resultados de similaridade, não troca de modelo e não usa dados simulados
      (ADR-010). A disponibilidade do Clay v1.5 e de uma base global compatível ainda não foi
      validada e é pré-requisito técnico explícito.
    responsibilities:
      - Validar a compatibilidade e a disponibilidade do modelo e da base.
      - Gerar embeddings e consultar a base de similaridade.
      - Registrar modelo, base, métrica e procedência.
    depends_on:
      - component: RunContext
        interaction: Usa a porta de acesso às ferramentas, a política de tentativas e o status das dependências.
        style: sync
    dependents:
      - component: PipelineCli
        interaction: Pede as correspondências para as maiores ilhas.
    external_dependencies:
      - name: Servidor MCP geo-foundation-models (embed_tile em execução; embed_asset só se o tile vier de uma janela de ativo)
        kind: third-party-api
        purpose: Gerar embeddings Clay v1.5 em execução. lookup_embeddings e available_embedding_periods são só de desenvolvimento e validação.
      - name: Servidor MCP geo-embedding-search (search_embeddings em execução)
        kind: third-party-api
        purpose: Buscar embeddings armazenados por similaridade. store_embedding não é proposto (ADR-007).
      - name: Base global de embeddings compatível com Clay v1.5
        kind: other
        purpose: Conjunto de vetores de padrões urbanos comparáveis, cuja existência ainda é validada.
    entities:
      - name: IslandEmbedding
        identifier: embedding_id
        attributes: [embedding_id, model_version, dimensions, source_tile, acquired, vector_ref]
        references:
          - entity: HeatIsland
            owned_by: HeatIslandDetector
            relationship: cada embedding descreve uma ilha de calor
      - name: SimilarMatch
        identifier: match_id
        attributes: [match_id, rank, location, similarity_score, metric, dataset, metadata]
        references:
          - entity: IslandEmbedding
            owned_by: SimilaritySearch
            relationship: cada correspondência responde a um embedding de ilha

  - name: MitigationAdvisor
    summary: Gera sugestões de mitigação do calor urbano a partir da cobertura do solo.
    behaviour: >
      Aplica uma tabela de regras determinística sobre a cobertura dominante e as demais classes
      da ilha, com ao menos uma sugestão por ilha, citando ilha, classe e participação em área.
      Não afirma nem estima redução de temperatura. Sem informação de cobertura, diz que não há
      base para sugestão específica. Não lê nem grava arquivos.
    responsibilities:
      - Manter a tabela de regras de sugestão por classe de cobertura.
      - Montar as sugestões com a evidência que as motivou.
    depends_on: []
    dependents:
      - component: PipelineCli
        interaction: Pede as sugestões depois da detecção das ilhas.
    external_dependencies: []
    entities:
      - name: MitigationSuggestion
        identifier: suggestion_id
        attributes: [suggestion_id, land_cover_class, area_share, suggestion_key, evidence]
        references:
          - entity: HeatIsland
            owned_by: HeatIslandDetector
            relationship: cada sugestão se refere a uma ilha de calor

  - name: OutputWriter
    summary: Grava as saídas do corte inicial e as saídas finais, sempre de forma atômica.
    behaviour: >
      No primeiro corte (walking skeleton), recebe a LST e o RunContext, lê os pixels pela referência
      pixel_grid_ref e grava o PNG de temperatura (com legenda e unidade) e o arquivo de resumo de
      execução (cena, datas, janelas, nuvens, pixels válidos, LST mínima, média e máxima, tempos por
      etapa). Sem nenhum pixel válido, grava só o resumo, com as estatísticas marcadas como
      indisponíveis e sem valores inventados, não grava o PNG e informa ao PipelineCli que o corte
      falhou. Na execução completa, grava o GeoJSON das ilhas, o GeoJSON do mapa de calor H3, o PNG
      final e o relatório. Sem ilhas, grava um FeatureCollection vazio válido, preserva o mapa e o PNG
      e declara no relatório que nada foi detectado, ou que o limiar não é confiável, e que sugestões
      e similaridade não se aplicam. Quando a similaridade ficou incompleta por falha de uma
      dependência de embeddings (ADR-010), grava todas as demais saídas e o relatório com a seção de
      padrões semelhantes marcada como incompleta, com o motivo, sem vetores nem correspondências
      inventados. O relatório traz data de referência, janelas, procedência, métrica, base, tempos e a
      política de tentativas efetiva.
    responsibilities:
      - Gravar o PNG de temperatura e o resumo de execução do primeiro corte.
      - Gravar as saídas finais sem deixar arquivo parcial.
      - Montar o relatório com as seções exigidas.
    depends_on:
      - component: RunContext
        interaction: Lê procedência, tempos, status das dependências e política efetiva para o resumo e o relatório.
        style: sync
    dependents:
      - component: PipelineCli
        interaction: Entrega os dados para gravação, no corte e na execução completa.
    external_dependencies:
      - name: Sistema de arquivos local
        kind: other
        purpose: Gravar GeoJSON, PNG, resumo e relatório.
    entities:
      - name: ExecutionSummary
        identifier: summary_id
        attributes: [summary_id, run_id, scene_id, acquired_at, reference_date, initial_window, fallback_window, cloud_cover, valid_pixel_count, statistics_available, lst_min, lst_mean, lst_max, step_timings, files]
        references:
          - entity: SceneSelection
            owned_by: LandsatSceneSelector
            relationship: o resumo descreve a cena usada
          - entity: LstRaster
            owned_by: LstCalculator
            relationship: o resumo traz as estatísticas da LST
          - entity: RunRecord
            owned_by: RunContext
            relationship: o resumo repete o run_id da execução
      - name: RunReport
        identifier: report_id
        attributes: [report_id, run_id, files, sections, similarity_status, generated_at]
        references:
          - entity: HeatIsland
            owned_by: HeatIslandDetector
            relationship: o relatório descreve as ilhas de calor
          - entity: SimilarMatch
            owned_by: SimilaritySearch
            relationship: o relatório lista as correspondências
          - entity: MitigationSuggestion
            owned_by: MitigationAdvisor
            relationship: o relatório traz as sugestões
          - entity: RunRecord
            owned_by: RunContext
            relationship: o relatório repete o run_id da execução

  - name: RunContext
    summary: Contexto de execução compartilhado e explícito, sem estado global mutável.
    behaviour: >
      Cria o identificador da execução (run_id) ao nascer, e é a única origem dele: RunReport e
      ExecutionSummary só o repetem. Reúne a configuração, a política de timeout e de tentativas
      (tempo limite, máximo de tentativas, espera inicial, fator de crescimento e espera máxima),
      o log, os tempos por etapa, as contagens, a procedência e o status de cada dependência externa.
      Oferece a porta de acesso às ferramentas, cujas implementações são o cliente MCP próprio da
      aplicação, independente do Kiro IDE, e os clientes diretos de STAC e Overpass, escolhidos por
      configuração, além da leitura direta de GeoTIFF configurada (ADR-008). Lê segredos de variáveis
      de ambiente de um arquivo .env fora do git, nunca os grava em log, relatório ou resumo.
      Nunca troca dados reais por simulados.
    responsibilities:
      - Gerar o run_id e carregar e validar a configuração e os segredos.
      - Aplicar timeout e tentativas às chamadas externas.
      - Registrar tempos, contagens, procedência e status das dependências.
    depends_on: []
    dependents:
      - component: PipelineCli
        interaction: Cria o contexto e o passa às etapas.
      - component: AreaOfInterest
        interaction: Lê a configuração e registra a procedência.
      - component: LandsatSceneSelector
        interaction: Usa a porta de ferramentas e registra a cena.
      - component: LstCalculator
        interaction: Usa a porta de leitura de raster e registra tempos.
      - component: LandCoverProvider
        interaction: Usa a porta de dados vetoriais e registra a consulta.
      - component: HeatIslandDetector
        interaction: Registra tempos e contagens.
      - component: SimilaritySearch
        interaction: Usa a porta de ferramentas e registra o status das dependências.
      - component: OutputWriter
        interaction: Lê os registros para o resumo e o relatório.
    external_dependencies:
      - name: Servidores MCP configurados (stdio)
        kind: other
        purpose: Destino do cliente MCP próprio da aplicação em execução.
      - name: Arquivo .env e arquivo de configuração
        kind: other
        purpose: Segredos e parâmetros, fora do repositório.
    entities:
      - name: RunRecord
        identifier: run_id
        attributes: [run_id, effective_config, timeout_policy, retry_policy, step_timings, counts, provenance_entries, log_path]
      - name: DependencyStatus
        identifier: dependency_name
        attributes: [dependency_name, kind, available, validated_at, detail]
```

## Diagrama de componentes

```mermaid
graph TD
  PipelineCli["PipelineCli"] -->|"obtem a area"| AreaOfInterest["AreaOfInterest"]
  PipelineCli -->|"obtem a cena"| LandsatSceneSelector["LandsatSceneSelector"]
  PipelineCli -->|"obtem a LST"| LstCalculator["LstCalculator"]
  PipelineCli -->|"obtem o uso do solo"| LandCoverProvider["LandCoverProvider"]
  PipelineCli -->|"obtem celulas e ilhas"| HeatIslandDetector["HeatIslandDetector"]
  PipelineCli -->|"obtem similares"| SimilaritySearch["SimilaritySearch"]
  PipelineCli -->|"obtem sugestoes"| MitigationAdvisor["MitigationAdvisor"]
  PipelineCli -->|"entrega para gravar"| OutputWriter["OutputWriter"]
  PipelineCli -->|"cria e passa"| RunContext["RunContext"]
  AreaOfInterest -->|"configuracao"| RunContext
  LandsatSceneSelector -->|"ferramentas e tentativas"| RunContext
  LstCalculator -->|"leitura de raster"| RunContext
  LandCoverProvider -->|"dados vetoriais"| RunContext
  HeatIslandDetector -->|"tempos e contagens"| RunContext
  SimilaritySearch -->|"ferramentas e status"| RunContext
  OutputWriter -->|"registros do resumo e do relatorio"| RunContext
```

<!-- Text fallback: PipelineCli chama cada um dos oito componentes de etapa (AreaOfInterest, LandsatSceneSelector, LstCalculator, LandCoverProvider, HeatIslandDetector, SimilaritySearch, MitigationAdvisor, OutputWriter) e cria o RunContext. Sete das etapas (todas menos MitigationAdvisor) dependem apenas do RunContext. MitigationAdvisor e RunContext não dependem de ninguém. Não há ciclos. -->

## Resumo dos componentes

| Component | Purpose | Depends On | Dependents | Entities Owned |
|---|---|---|---|---|
| PipelineCli | Orquestra as etapas e define o código de saída | RunContext e as oito etapas | nenhum | nenhuma |
| AreaOfInterest | Valida a área e aplica o padrão de Denver | RunContext | PipelineCli | AreaDefinition |
| LandsatSceneSelector | Escolhe a cena Landsat de forma determinística | RunContext | PipelineCli | SceneSelection |
| LstCalculator | Calcula a LST em graus Celsius e grava a grade local | RunContext | PipelineCli | LstRaster |
| LandCoverProvider | Recupera e prepara uso do solo e edificações | RunContext | PipelineCli | LandCoverLayer |
| HeatIslandDetector | Agrega em H3, classifica a cobertura e detecta as ilhas | RunContext | PipelineCli | HeatCell, HeatIsland |
| SimilaritySearch | Embeddings Clay v1.5 e busca de padrões semelhantes | RunContext | PipelineCli | IslandEmbedding, SimilarMatch |
| MitigationAdvisor | Sugestões de mitigação por regras | nenhuma | PipelineCli | MitigationSuggestion |
| OutputWriter | Grava o PNG e o resumo do corte e as saídas finais | RunContext | PipelineCli | ExecutionSummary, RunReport |
| RunContext | Gera o run_id; configuração, tentativas, tempos, procedência e status | nenhuma | PipelineCli e sete etapas | RunRecord, DependencyStatus |

## Posse das entidades

| Entity | Owning Component | Identifier | Attributes | References |
|---|---|---|---|---|
| AreaDefinition | AreaOfInterest | area_id | area_id, geometry, bbox, origin | nenhuma |
| SceneSelection | LandsatSceneSelector | scene_id | scene_id, platform, collection, provider, acquired_at, cloud_cover, reference_date, initial_window, fallback_window, selected_window, asset_hrefs, calibration_ref | AreaDefinition |
| LstRaster | LstCalculator | lst_id | lst_id, pixel_grid_ref, crs, resolution, unit, nodata_value, valid_pixel_count, lst_min, lst_mean, lst_max, statistics_available, mask_summary | SceneSelection |
| LandCoverLayer | LandCoverProvider | layer_id | layer_id, land_use_polygons, building_footprints, query, extracted_at, tile_log, completeness_status, source_notes | AreaDefinition |
| HeatCell | HeatIslandDetector | h3_index | h3_index, lst_mean, valid_pixel_count, dominant_cover, is_hot | LstRaster, LandCoverLayer |
| HeatIsland | HeatIslandDetector | island_id | island_id, rank, cell_count, area_km2, lst_mean, lst_max, dominant_cover, centroid, cell_indexes | nenhuma |
| IslandEmbedding | SimilaritySearch | embedding_id | embedding_id, model_version, dimensions, source_tile, acquired, vector_ref | HeatIsland |
| SimilarMatch | SimilaritySearch | match_id | match_id, rank, location, similarity_score, metric, dataset, metadata | IslandEmbedding |
| MitigationSuggestion | MitigationAdvisor | suggestion_id | suggestion_id, land_cover_class, area_share, suggestion_key, evidence | HeatIsland |
| ExecutionSummary | OutputWriter | summary_id | summary_id, run_id, scene_id, acquired_at, reference_date, initial_window, fallback_window, cloud_cover, valid_pixel_count, statistics_available, lst_min, lst_mean, lst_max, step_timings, files | SceneSelection, LstRaster, RunRecord |
| RunReport | OutputWriter | report_id | report_id, run_id, files, sections, similarity_status, generated_at | HeatIsland, SimilarMatch, MitigationSuggestion, RunRecord |
| RunRecord | RunContext | run_id | run_id, effective_config, timeout_policy, retry_policy, step_timings, counts, provenance_entries, log_path | nenhuma |
| DependencyStatus | RunContext | dependency_name | dependency_name, kind, available, validated_at, detail | nenhuma |

O `run_id` nasce no `RunContext` (`RunRecord.run_id`). `ExecutionSummary.run_id` e `RunReport.run_id` apenas o repetem; cada um tem o seu próprio identificador.

## Dependências externas

| Component | Dependency | Kind | Purpose |
|---|---|---|---|
| LandsatSceneSelector | Servidor MCP geo-stac | third-party-api | Descobrir coleções e cenas |
| LandsatSceneSelector | Catálogo USGS Landsat, coleção landsat-c2l1 | object-store | Bandas em DN de nível 1 e calibração MTL |
| LstCalculator | Servidor MCP geo-raster | third-party-api | Ler janelas de pixels |
| LstCalculator | Leitura direta de GeoTIFF (alternativa configurada, ADR-008) | other | Ler ativos Landsat autenticados |
| LstCalculator | Ativos Landsat (GeoTIFF) | object-store | Pixels em DN |
| LandCoverProvider | Servidor MCP geo-vector | third-party-api | Feições OpenStreetMap |
| LandCoverProvider | Overpass API (alternativa direta configurada) | third-party-api | Feições OpenStreetMap |
| LandCoverProvider | Servidor MCP geo-ops | third-party-api | Só desenvolvimento e conferência de amostras; reprojeção e validação em execução são locais (ADR-009) |
| HeatIslandDetector | Servidor MCP geo-index | third-party-api | Conferência de amostras de índices H3 |
| SimilaritySearch | Servidor MCP geo-foundation-models | third-party-api | Embeddings Clay v1.5 em execução (`embed_tile`); `lookup_embeddings` e `available_embedding_periods` só em desenvolvimento e validação |
| SimilaritySearch | Servidor MCP geo-embedding-search | third-party-api | Busca por similaridade em execução (`search_embeddings`); `store_embedding` não proposto |
| SimilaritySearch | Base global de embeddings compatível | other | Padrões urbanos comparáveis (não validada) |
| OutputWriter | Sistema de arquivos local | other | Saídas |
| RunContext | Servidores MCP configurados e arquivos .env e de configuração | other | Cliente MCP próprio e segredos |

### Servidores MCP sem uso em execução

- `geo-query`: o motor DuckDB responde e expõe `ST_ClusterDBSCAN` e `ST_ClusterKMeans`, mas a execução da aplicação não o usa. O método de detecção aprovado agrupa células H3 adjacentes (FR5.4), e FR5.7 não permite outro algoritmo de clustering sem a sua aprovação. Detalhes e a diferença para o DBSCAN do curso estão em `design.md`.
- `geo-ops` `spatial_join` e `overlay`, e `geo-raster` `zonal_statistics`: não há requisito aprovado que os peça em execução; a classificação de cobertura por célula e a sobreposição rodam localmente (ADR-009).

## Dependências das decisões

| Comportamento do catálogo | Depende de | Estado da decisão |
|---|---|---|
| Recuperação do uso do solo em partes, com filtro de camadas e sem truncar dados em silêncio (LandCoverProvider) | ADR-004 | Aprovado, sujeito à validação real da fonte |
| Busca global só com base global verificada (SimilaritySearch) | ADR-007 | Aprovado |
| Leitura direta de GeoTIFF autenticado (LstCalculator, RunContext) | ADR-008 | Aprovado, com credenciais seguras |
| Matemática de pixels, agregação H3, classificação e agrupamento por adjacência locais (LstCalculator, HeatIslandDetector, LandCoverProvider) | ADR-009 | Aprovado |
| Execução parcial quando uma dependência de embeddings falha (PipelineCli, SimilaritySearch, OutputWriter) | ADR-010 | Aprovado |

A arquitetura é híbrida (ADR-009): servidores MCP para integrações externas, descoberta de dados e operações geoespaciais adequadas, e processamento local em Python para o cálculo em massa. As ferramentas MCP também servem em desenvolvimento para validar e conferir os resultados locais, e nunca para chamadas individuais por pixel.

## Rationale

| Component | Por que é um bloco separado |
|---|---|
| PipelineCli | Único ponto que conhece a ordem das etapas e o código de saída; as etapas não se chamam entre si |
| AreaOfInterest | Regras próprias de validação, sem rede, com ciclo de mudança independente das fontes de dados |
| LandsatSceneSelector | Regras de elegibilidade e desempate da cena; muda com o provedor e o catálogo |
| LstCalculator | Matemática determinística da LST, testável com fixtures sem rede |
| LandCoverProvider | Isola a fonte OpenStreetMap, seus limites e a recuperação em partes |
| HeatIslandDetector | Concentra as regras de H3, limiar, cobertura dominante e ranking, que dependem das mesmas células |
| SimilaritySearch | Isola Clay v1.5, a base de embeddings e a validação de compatibilidade, que mudam por razões externas |
| MitigationAdvisor | Tabela de regras testável sem arquivos, decidida em [Q4] |
| OutputWriter | Formato e gravação atômica das saídas do corte e finais, independentes das regras de análise |
| RunContext | Preocupações transversais de US9.1 em um lugar só, passado de forma explícita, decidido em [Q3] |

**Alternativas rejeitadas:** o corte em seis componentes mais grossos (`Ingestion` e `Analysis`) foi rejeitado em [Q1]: reuniria várias histórias em um bloco e dificultaria testes e rastreabilidade. Serviços separados ou arquitetura orientada a eventos foram descartados: a aplicação é uma CLI local de usuário único (ver ADR-001). Deixar o `PipelineCli` gravar o PNG e o resumo do corte foi rejeitado: ele não tem arquivo nem entidade, e a gravação atômica e os formatos já são do `OutputWriter`.

## Validação das ferramentas MCP

Esta validação usou só chamadas de leitura, em tempo de desenvolvimento, pelo Kiro. Elas confirmam nomes, esquemas de entrada publicados e algumas capacidades. Não são o acesso da aplicação em execução, e nada aqui valida o Clay v1.5 nem uma base global de embeddings.

Os oito servidores respondem com estas ferramentas: `geo-stac` (list_collections, stac_search, stac_search_multi), `geo-vector` (vector_features), `geo-raster` (read_window, band_math, zonal_statistics, zonal_band_math), `geo-ops` (buffer, convex_hull, overlay, simplify, spatial_join, transform_crs, validate_geometry), `geo-index` (index_cell), `geo-query` (spatial_sql), `geo-foundation-models` (embed_tile, embed_asset, embed_assets, lookup_embeddings, available_embedding_periods, segment, detect_change, detect_change_from_assets, change_map) e `geo-embedding-search` (search_embeddings, store_embedding).

| Verificação | Resultado |
|---|---|
| `geo-stac` list_collections, catálogo USGS | Há `landsat-c2l1` (Level-1, DN, Landsat 8 e 9, atual) e `landsat-c2l2-st` |
| `geo-stac` list_collections, Planetary Computer | `landsat-c2-l1` termina em 2013 (sem Landsat 8 e 9); `landsat-c2-l2` já traz temperatura de superfície pronta |
| `geo-stac` stac_search_multi, Denver, 30 dias, `landsat-c2l1` | 3 cenas Landsat 9 (path 034 e 033, row 032 e 033) com nuvens de 96,04%, 1,3% e 0,35%; bandas `lwir11`, `red`, `nir08`, `qa_pixel` e `MTL.json` presentes; a cena de path 034 row 032 cobre toda a área padrão |
| `geo-raster` read_window sobre a banda 10 da cena USGS | Falhou com "asset is too small to be a valid TIFF" |
| `geo-index` index_cell, centro de Denver, H3 resolução 9 | Devolveu `89268cda80bffff` |
| `geo-query` spatial_sql, motor DuckDB | Respondeu e listou `ST_ClusterDBSCAN` e `ST_ClusterKMeans` |
| `geo-foundation-models` available_embedding_periods | Só `2024-06` e `2025-06` |
| `geo-foundation-models` lookup_embeddings (descrição) | Embeddings Clay v1.5 de 1024 dimensões, do Sentinel-2, busca por bbox, no máximo 50 registros por chamada; não chamada |
| `geo-embedding-search` search_embeddings (descrição) | Devolve embeddings armazenados por similaridade decrescente; vazio quando nada foi armazenado; não chamada |
| `geo-vector` vector_features, caixa de 0,01 grau no centro de Denver, sem filtro | Rejeitado: 36.011 feições, contra o limite configurado |
| `geo-vector` vector_features, mesma caixa, camada `building` | Falhou na fonte `overpass-api.de` após 3 tentativas |

## Achados da validação que afetam a arquitetura

- **A1 Acesso aos pixels Landsat de nível 1:** a cena existe e tem as bandas e a calibração, mas a leitura do GeoTIFF falhou, o que indica que o endereço do USGS não é aberto sem autenticação. A coleção do Planetary Computer não tem Landsat 8 e 9 de nível 1. Tratado pelo ADR-008 (leitura direta configurada, com credenciais seguras).
- **A2 Limites do `geo-vector`:** um trecho de cerca de 1 km2 do centro devolveu 36.011 feições sem filtro, e o limite padrão é 2.000 por chamada. A área padrão tem cerca de 1.100 km2. A recuperação precisa de divisão em partes menores e filtro de camadas, e a fonte pública `overpass-api.de` falhou numa tentativa. Tratado pelo ADR-004, sujeito à validação real da fonte (contagens por camada e estabilidade). Estimativa de ordem de grandeza e regra para adotar a Overpass direta como principal: ver ADR-004.
- **A3 Busca global:** `search_embeddings` só busca o que está armazenado. `lookup_embeddings` publica Sentinel-2 em apenas dois meses (junho de 2024 e junho de 2025), enquanto a cena da execução é recente e vem do Landsat. Uma base global existe só se alguém a povoar, e montá-la não está nos requisitos. Tratado pelo ADR-007.
- **A4 Volume de dados em lote:** `index_cell` aceita um ponto por chamada, e `overlay`, `spatial_join` e `zonal_statistics` recebem GeoJSON inline. Para a área padrão isso seria milhões de pixels e milhares de células por MCP, o que não é prático. Tratado pelo ADR-009 (aprovado).
- **A5 Modelo Clay:** `embed_tile` exige um identificador de modelo do registro do servidor e aceita no máximo 1024 por 1024 pixels. O identificador de Clay v1.5 ainda não foi confirmado, e a disponibilidade do Clay v1.5 não está validada.

## Uso do MCP: desenvolvimento e execução

| Aspecto | Tempo de desenvolvimento | Execução da aplicação |
|---|---|---|
| Quem chama | O Kiro, pelos servidores MCP conectados ao IDE | O `RunContext`, por um cliente MCP próprio, independente do Kiro IDE [Q2] |
| Finalidade | Explorar, validar nomes, esquemas e disponibilidade (OQ1, OQ2) e conferir os resultados locais por amostragem | Descoberta de cenas, dados vetoriais limitados, leitura de janelas, embeddings e busca; nunca chamadas por pixel |
| Configuração | Arquivo de configuração MCP do Kiro | Arquivo de configuração da aplicação e `.env` fora do git |
| Falha | Registrada como achado | Vira mensagem que nomeia a etapa, pedido de aprovação (ADR-007) e código de saída |
| Dados simulados | Nunca | Nunca (FR9.6) |

## Achados da etapa anterior (R-08 a R-10)

| Achado | Efeito arquitetural | Bloqueia? |
|---|---|---|
| R-08 (histórias): a ordem de dependência de `stories.md` sugere que US7.1 depende de US6.1 | Nenhum. Aqui `SimilaritySearch` recebe as ilhas de `HeatIslandDetector` e não depende de `OutputWriter` nem do mapa. Texto a alinhar em `stories.md` | Não |
| R-09 (histórias): o resumo do corte deve trazer a data de referência e as janelas e dizer o que ocorre sem pixel válido | Decidido pela pessoa: sem pixel válido, o `OutputWriter` grava o resumo com estatísticas indisponíveis, sem valores inventados, e o `PipelineCli` termina com código diferente de zero. `stories.md` foi atualizado com esse comportamento (AC3.1.5) e a lista de critérios do corte inclui AC2.1.6 | Não |
| R-10 (histórias): FR5.5 pede a área arredondada a 6 casas para o desempate | `HeatIslandDetector` calcula a área com as áreas exatas das células H3 e compara arredondada a 6 casas | Não |
