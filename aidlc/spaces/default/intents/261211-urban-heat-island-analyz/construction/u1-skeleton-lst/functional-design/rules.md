# Regras de negócio — U1 `u1-skeleton-lst`

## Sources

- `requirements.md` (FR1 a FR3, FR9.3, FR9.4, FR9.6, NFR1 a NFR8), `stories.md` (US1.1, US2.1, US3.1, US9.1) e `unit-of-work.md` (U1).
- `components.md` e `contract-summary.md` (C8, C9, C10 e C11), `decisions.md` (ADR-002, ADR-003, ADR-005, ADR-008, ADR-009, ADR-010).
- Decisões de projeto D1 a D9 de `functional-spec.md`, que a pessoa confirma neste portão.

## Regras

```yaml
rules:
  # BR1: Área de interesse (AreaOfInterest)
  - id: BR1.1
    statement: Sem área informada, a área é Denver.
    category: policy
    applies_to: AreaOfInterest
    trigger: A execução começa sem bbox, GeoJSON nem área na configuração.
    logic: "IF nenhuma área foi informada THEN usar o bbox [-105.1, 39.6, -104.7, 39.9] (oeste, sul, leste, norte, WGS84) com origin=default."
    on_violation: Não se aplica.
    source: FR1.2
  - id: BR1.2
    statement: A área vem da CLI ou da configuração, sem alterar código.
    category: policy
    applies_to: AreaOfInterest, PipelineCli
    trigger: A pessoa informa --bbox, --geojson ou a seção de área do arquivo de configuração.
    logic: "IF a CLI informa área THEN ela vale; ELSE IF a configuração informa THEN ela vale; ELSE BR1.1. IF --bbox e --geojson juntos THEN uso inválido."
    on_violation: Código de saída 2 com mensagem que nomeia as duas opções em conflito.
    source: FR1.1, FR1.3
  - id: BR1.3
    statement: A geometria é validada antes de qualquer acesso à rede.
    category: validation
    applies_to: AreaOfInterest
    trigger: Área resolvida por BR1.1 ou BR1.2.
    logic: "IF algum valor não é finito, ou longitude fora de -180 a 180, ou latitude fora de -90 a 90, ou oeste maior ou igual a leste, ou sul maior ou igual a norte, ou GeoJSON vazio, sem Polygon ou MultiPolygon, com anel aberto, com menos de 4 posições ou autointersectado THEN rejeitar. Feature e FeatureCollection com uma só geometria são aceitos."
    on_violation: Código de saída 2. A mensagem diz o campo (por exemplo, longitude oeste) e o motivo (por exemplo, fora do intervalo de -180 a 180). Nada é processado.
    source: FR1.4
  - id: BR1.4
    statement: A área normalizada tem identificador determinístico.
    category: calculation
    applies_to: AreaOfInterest
    trigger: Área validada.
    logic: "area_id é o hash da geometria normalizada (anéis fechados, ordem de coordenadas canônica, 6 casas decimais). bbox é o envelope da geometria. A mesma área gera o mesmo area_id."
    on_violation: Não se aplica.
    source: FR1.1, NFR1

  # BR2: Cena Landsat (LandsatSceneSelector)
  - id: BR2.1
    statement: A data de referência é a data de execução em UTC, ou a informada.
    category: policy
    applies_to: LandsatSceneSelector, PipelineCli
    trigger: Início da busca de cena.
    logic: "IF --reference-date informada THEN usá-la; ELSE usar a data atual em UTC. IF a data informada está no formato inválido ou é posterior à data atual em UTC THEN uso inválido."
    on_violation: Código de saída 2 com a mensagem do campo reference-date e o motivo.
    source: FR2.8
  - id: BR2.2
    statement: As duas janelas de busca terminam na data de referência, inclusive.
    category: calculation
    applies_to: LandsatSceneSelector
    trigger: Data de referência definida.
    logic: "Janela inicial: de (referência menos 15 dias) a referência, 16 dias com os dois extremos incluídos. Janela de fallback: de (referência menos 29 dias) a referência, 30 dias com os dois extremos incluídos. A consulta ao catálogo usa o início do primeiro dia e o fim do último dia, em UTC."
    on_violation: Não se aplica.
    source: FR2.8
  - id: BR2.3
    statement: Só cena elegível é considerada.
    category: constraint
    applies_to: LandsatSceneSelector
    trigger: Resposta do catálogo.
    logic: "Elegível quando: coleção landsat-c2l1, plataforma LANDSAT_8 ou LANDSAT_9, cobertura de nuvens estritamente menor que 20 e a geometria da cena cobre toda a área de interesse (sem mosaico). Cena sem cobertura de nuvens informada não é elegível."
    on_violation: A cena é descartada da lista e a contagem de descartes por motivo vai para o log.
    source: FR2.3, FR2.9
  - id: BR2.4
    statement: A escolha entre cenas elegíveis é determinística.
    category: policy
    applies_to: LandsatSceneSelector
    trigger: Mais de uma cena elegível.
    logic: "Ordenar por aquisição mais recente, depois menor cobertura de nuvens, depois menor scene_id em ordem lexicográfica; escolher a primeira."
    on_violation: Não se aplica.
    source: FR2.3
  - id: BR2.5
    statement: O fallback de 30 dias só ocorre sem cena elegível na janela inicial.
    category: policy
    applies_to: LandsatSceneSelector
    trigger: Janela inicial sem cena elegível.
    logic: "IF a janela inicial tem pelo menos uma cena elegível THEN selected_window=initial; ELSE repetir a busca na janela de fallback com as mesmas regras BR2.3 e BR2.4 e registrar selected_window=fallback."
    on_violation: Não se aplica.
    source: FR2.4
  - id: BR2.6
    statement: Sem cena elegível, a falha informa área, datas e limite.
    category: validation
    applies_to: LandsatSceneSelector
    trigger: Nenhuma cena elegível nas duas janelas.
    logic: "THEN lançar PipelineStageError(stage=scene-selection, category=data_unavailable) com a área, as duas janelas e o limite de nuvens de 20 por cento. A categoria é distinta de falha de rede (source_unavailable). Nunca usar cena acima do limite nem dados simulados."
    on_violation: Código de saída 1; o resumo de execução registra a falha (BR5.6).
    source: FR2.7
  - id: BR2.7
    statement: A disponibilidade dos dados é validada antes de processar.
    category: validation
    applies_to: LandsatSceneSelector
    trigger: Cena escolhida.
    logic: "O seletor valida só os metadados do catálogo, sem baixar ativo: a coleção landsat-c2l1 existe, a cena traz os ativos lwir11, red, nir08, qa_pixel e mtl e a propriedade de cobertura de nuvens (eo:cloud_cover) com valor numérico. As chaves reais dos ativos e o nome da propriedade são os que a sonda de acesso real confirma (BR3.12); a tabela de chaves fica em constantes nomeadas. A leitura e a validação do conteúdo do MTL (coeficientes) pertencem ao LstCalculator (BR3.12)."
    on_violation: PipelineStageError(stage=scene-selection, category=data_unavailable) com mensagem que nomeia o ativo ou a propriedade ausente. Código de saída 1.
    source: FR2.5, FR2.6
  - id: BR2.8
    statement: A data de referência e as janelas constam em todo resumo que chegou à busca.
    category: policy
    applies_to: LandsatSceneSelector, OutputWriter
    trigger: Gravação do resumo de execução.
    logic: "IF a execução chegou à etapa de cena THEN o resumo traz reference_date, initial_window, fallback_window e a janela que forneceu a cena (ou a indicação de que nenhuma forneceu)."
    on_violation: O resumo é considerado incompleto e o teste de contrato falha.
    source: FR2.8

  # BR3: Temperatura da Superfície Terrestre (LstCalculator)
  - id: BR3.1
    statement: A leitura de pixels é por janela, na mesma grade para as quatro bandas.
    category: calculation
    applies_to: LstCalculator
    trigger: Cena validada.
    logic: "Projetar o bbox da área para o CRS do raster (BR3.7), arredondar a janela para fora até pixels inteiros, recortá-la ao raster e ler a mesma janela das bandas 10, 4, 5 e QA_PIXEL pela porta de leitura de raster."
    on_violation: Janela vazia (área fora do raster) ou leitura falha gera PipelineStageError(stage=lst) com a banda e o motivo; sem dados simulados.
    source: FR3.6, FR9.6
  - id: BR3.2
    statement: DN da banda 10 vira radiância e temperatura de brilho.
    category: calculation
    applies_to: LstCalculator
    trigger: Pixels lidos.
    logic: "radiancia = RADIANCE_MULT_BAND_10 vezes DN mais RADIANCE_ADD_BAND_10. temperatura_brilho_K = K2 dividido por ln(K1 dividido por radiancia mais 1). Radiância menor ou igual a 0 invalida o pixel (motivo radiance_invalid)."
    on_violation: Pixel mascarado, contado em mask_summary.
    source: FR3.1
  - id: BR3.3
    statement: O NDVI usa a refletância do topo da atmosfera das bandas 4 e 5.
    category: calculation
    applies_to: LstCalculator
    trigger: Pixels lidos.
    logic: "refletancia = (MULT vezes DN mais ADD) dividido por seno(SUN_ELEVATION). Refletância negativa (comum em água escura) é levada a 0 só para o NDVI, e a contagem de pixels ajustados vai para counts.reflectance_clamped; o pixel continua válido. Refletância acima de 1 não é alterada. NDVI = (nir menos red) dividido por (nir mais red). IF nir mais red é igual a 0, ou algum valor não é finito THEN pixel inválido (motivo ndvi_invalid). Com refletâncias não negativas o NDVI de um pixel válido está sempre entre -1,0 e 1,0."
    on_violation: Pixel mascarado (ndvi_invalid), contado em mask_summary.
    source: FR3.2
  - id: BR3.4
    statement: A emissividade vem do NDVI por limiares.
    category: calculation
    applies_to: LstCalculator
    trigger: NDVI calculado.
    logic: "Constantes: água 0,991, solo 0,971, vegetação 0,987. IF NDVI menor que 0 THEN emissividade = 0,991 (tratado como água); IF NDVI de 0 até menos de 0,2 THEN 0,971; IF NDVI maior que 0,5 THEN 0,987; ELSE Pv = ((NDVI menos 0,2) dividido por 0,3) ao quadrado e emissividade = 0,987 vezes Pv mais 0,971 vezes (1 menos Pv). NDVI negativo também ocorre em sombra e neve, onde a emissividade de água é aproximação (BR3.13)."
    on_violation: Não se aplica. As constantes ficam em constantes nomeadas, nunca vêm de dado externo.
    source: FR3.3
  - id: BR3.5
    statement: A LST usa a correção mono-window e sai em graus Celsius.
    category: calculation
    applies_to: LstCalculator
    trigger: Temperatura de brilho e emissividade calculadas.
    logic: "Todas as grandezas em unidades do SI: comprimento de onda lambda = 10,895 micrometros = 10,895 vezes 10 elevado a -6 metro (banda 10), BT em kelvin, rho = 1,438 vezes 10 elevado a -2 metro kelvin. LST_K = BT dividido por (1 mais (lambda vezes BT dividido por rho) vezes ln(emissividade)). LST_C = LST_K menos 273,15. Resultado não finito invalida o pixel (motivo lst_invalid). Um teste de unidade verifica um valor de referência conhecido (BT de 300 K e emissividade 0,98 dão LST de cerca de 301,4 K)."
    on_violation: Pixel mascarado, contado em mask_summary.
    source: FR3.3, FR3.4
  - id: BR3.6
    statement: Pixels sem dado confiável ficam mascarados, com um só motivo cada.
    category: validation
    applies_to: LstCalculator
    trigger: Antes e durante o cálculo.
    logic: "Mascarar, nesta ordem de precedência de motivo: fill (QA_PIXEL bit 0 ou DN da banda 10 igual a 0), dilated_cloud (bit 1), cirrus (bit 2), cloud (bit 3), cloud_shadow (bit 4), saturated (DN igual a 65535 na banda 10, 4 ou 5), outside_aoi (centro do pixel fora do polígono da área), radiance_invalid, ndvi_invalid, lst_invalid. Cada pixel mascarado conta uma só vez, no primeiro motivo. Pixel sem nenhum motivo conta na chave valid. mask_summary tem a chave valid mais uma chave por motivo, a soma de todas as chaves é o total de pixels da janela e valid é igual a valid_pixel_count. A banda QA_RADSAT não é usada: a saturação é detectada pelo DN máximo, e a sonda de acesso real confirma que isso basta (BR3.12)."
    on_violation: Não se aplica.
    source: FR3.5
  - id: BR3.7
    statement: Resolução, CRS e georreferência do raster de origem são preservados.
    category: constraint
    applies_to: LstCalculator
    trigger: Gravação de LstRaster.
    logic: "O raster de saída usa o mesmo CRS, o mesmo tamanho de pixel e a mesma origem alinhada à grade da janela; nodata_value é -9999,0; unit é degC. Toda conversão de coordenadas passa pelo módulo único de CRS de U1 (D4)."
    on_violation: PipelineStageError(stage=lst, category=internal) se o CRS não puder ser lido.
    source: FR3.6
  - id: BR3.8
    statement: A procedência do cálculo é registrada.
    category: policy
    applies_to: LstCalculator, RunContext
    trigger: LST calculada.
    logic: "Registrar uma ProvenanceEntry com cena, data de aquisição, provedor, coleção, endereço sanitizado do MTL, os valores dos coeficientes usados e o nome da banda de qualidade (QA_PIXEL)."
    on_violation: Execução não termina com sucesso sem o registro.
    source: FR3.7, NFR2
  - id: BR3.9
    statement: Só produto em DN de nível 1 é calibrado, e produto já processado não é recalibrado.
    category: constraint
    applies_to: LstCalculator, LandsatSceneSelector
    trigger: Cena escolhida.
    logic: "IF a coleção é landsat-c2l1 THEN aplicar BR3.2 a BR3.5; ELSE (produto que já é LST processada) recusar a configuração com a mensagem de que a calibração de DN não é aplicada a produto já processado e que essa configuração não é suportada nesta versão."
    on_violation: PipelineStageError(stage=scene-selection, category=validation). Código de saída 1.
    source: FR3.8
  - id: BR3.10
    statement: Sem pixel válido, as estatísticas ficam indisponíveis, nunca preenchidas.
    category: validation
    applies_to: LstCalculator
    trigger: valid_pixel_count igual a 0.
    logic: "THEN statistics_available=false, lst_min, lst_mean e lst_max iguais a None e nenhum valor de temperatura é criado."
    on_violation: Ver BR5.5.
    source: FR3.5, NFR6
  - id: BR3.11
    statement: As estatísticas são de pixels válidos, em graus Celsius, com a unidade declarada.
    category: calculation
    applies_to: LstCalculator, OutputWriter
    trigger: valid_pixel_count maior que 0.
    logic: "lst_min, lst_mean e lst_max são calculados sobre os pixels válidos e exibidos com pelo menos uma casa decimal (duas no resumo) e a unidade degC ou °C em todas as saídas."
    on_violation: Não se aplica.
    source: FR3.4, NFR6
  - id: BR3.12
    statement: O acesso real aos pixels é validado antes de declarar sucesso com dados reais (a execução contra a fonte real está adiada para a etapa final de integração, por ADR-011; a regra e a sonda continuam implementadas).
    category: validation
    applies_to: LstCalculator, RunContext
    trigger: Primeira leitura da execução.
    logic: "O LstCalculator é dono da leitura de ativos autenticados, conforme ADR-008: o RunContext oferece, na porta de leitura de raster, a operação de baixar o texto de um ativo (usada para o MTL), com as mesmas credenciais do .env, timeout e tentativas. A sonda roda nesta ordem, antes de qualquer leitura grande: (1) credenciais presentes; (2) baixar o MTL e validar RADIANCE_MULT_BAND_10, RADIANCE_ADD_BAND_10, K1_CONSTANT_BAND_10, K2_CONSTANT_BAND_10, REFLECTANCE_MULT_BAND_4 e 5, REFLECTANCE_ADD_BAND_4 e 5 e SUN_ELEVATION, todos numéricos e finitos; (3) ler uma janela de 16 por 16 pixels da banda 10. A sonda também registra as chaves reais dos ativos e o nome real da propriedade de cobertura de nuvens devolvidos pelo catálogo, e falha se diferirem das constantes de BR2.7 sem que a tabela seja atualizada. Cada passo grava um DependencyStatus (credential, landsat_asset, mtl). Falha de autenticação no passo 2 ou 3 é category=authentication; arquivo que não é raster válido (por exemplo, pequeno demais) é source_unavailable; coeficiente ausente ou não numérico é data_unavailable nomeando o campo. Nunca usar dados simulados."
    on_violation: PipelineStageError(stage=lst) com a categoria acima e a ação sugerida (nomes das variáveis do .env a preencher, sem valores). Código de saída 1.
    source: FR9.6, ADR-008

  - id: BR5.9
    statement: O modo de demonstração sintética é explícito e sempre rotulado (ADR-011).
    category: policy
    applies_to: PipelineCli, OutputWriter, RunContext
    trigger: A pessoa passa --demo-synthetic.
    logic: "IF --demo-synthetic THEN gerar cena e rasters sintéticos determinísticos em memória, sem rede nem credencial, rodar o mesmo cálculo e as mesmas saídas, e rotular toda saída: título e rodapé do PNG com SINTÉTICO, NÃO É OBSERVAÇÃO DE SATÉLITE, data_origin=synthetic no resumo, scene_id=SYNTHETIC-DEMO e procedência com data_origin=synthetic. ELSE (execução real) dados sintéticos são recusados: nenhuma porta sintética é criada, e dependência indisponível falha (BR4.8). O modo sintético nunca é padrão nem fallback."
    on_violation: Teste de contrato falha se uma saída sintética não tiver o rótulo ou se a execução real aceitar dado sintético.
    source: FR9.6 (ajustado), ADR-011
  - id: BR3.13
    statement: As limitações científicas do cálculo simplificado são declaradas.
    category: policy
    applies_to: OutputWriter, LstCalculator
    trigger: Gravação do resumo de execução.
    logic: "O resumo traz sempre a nota de método (method_note): LST de uma banda sem correção atmosférica (sem vapor d'água nem temperatura atmosférica), refletância do topo da atmosfera, emissividade estimada só pelo NDVI com água assumida para NDVI negativo (sombra e neve também ocorrem aí), refletância negativa levada a 0, saturação detectada pelo DN máximo, sem validação contra medida de campo. A nota diz que os valores são estimativas para análise relativa entre áreas da mesma cena, e não temperatura absoluta calibrada."
    on_violation: O resumo é considerado incompleto e o teste de contrato falha.
    source: FR3.3, NFR6

  # BR4: Execução, resiliência e qualidade (RunContext e PipelineCli)
  - id: BR4.1
    statement: O run_id nasce uma vez, no RunContext.
    category: constraint
    applies_to: RunContext
    trigger: Criação do contexto.
    logic: "run_id = data e hora UTC (AAAAMMDDTHHMMSSZ) mais 8 hexadecimais aleatórios. ExecutionSummary e demais saídas só o repetem."
    on_violation: Não se aplica.
    source: ADR-005
  - id: BR4.2
    statement: Chamadas externas têm timeout e tentativas com espera crescente e limitada.
    category: constraint
    applies_to: RunContext
    trigger: Toda chamada de rede (STAC, leitura de raster, MCP).
    logic: "Tempo limite por chamada (padrão 60 s). Máximo de tentativas (padrão 3). Espera antes da tentativa n+1 = menor valor entre (espera inicial vezes fator elevado a n-1) e a espera máxima (padrões 1 s, 2,0 e 30 s). Só se repetem falhas transitórias (rede, indisponível, upstream); validação e autenticação não se repetem. Todas as chamadas de U1 só leem dados, então nenhuma tentativa repete efeito colateral."
    on_violation: Esgotadas as tentativas, ToolError vira PipelineStageError que nomeia a etapa.
    source: FR9.4
  - id: BR4.3
    statement: Segredos ficam em .env e nunca aparecem em saída.
    category: constraint
    applies_to: RunContext
    trigger: Leitura de credenciais e toda escrita de log, exceção, resumo, metadado ou procedência.
    logic: "Credenciais vêm de variáveis de ambiente de um arquivo .env fora do git, lidas só pelo RunContext e guardadas como SensitiveValue. Todo texto externo passa por sanitize_url, redact_mapping e redact_text. O arquivo .env.example lista os nomes das variáveis, sem valores. Os nomes finais das variáveis são definidos na validação de acesso real (BR3.12)."
    on_violation: Um teste de contrato falha se um segredo aparecer em qualquer saída.
    source: NFR3, FR9.6
  - id: BR4.4
    statement: Cada porta usa MCP por padrão, e a alternativa direta só por configuração.
    category: policy
    applies_to: RunContext
    trigger: Criação das portas de ferramentas e de leitura de raster.
    logic: "IF configuração explícita de cliente direto THEN usá-lo e registrar no relatório; ELSE usar o cliente MCP próprio (geo-stac para cena, geo-raster para pixels). Nunca trocar de implementação em silêncio depois de uma falha."
    on_violation: Não se aplica.
    source: FR2.2, ADR-003, ADR-008
  - id: BR4.5
    statement: Cada etapa registra duração e contagens.
    category: policy
    applies_to: RunContext
    trigger: Início e fim de cada etapa.
    logic: "Medir com relógio monotônico (duração nunca negativa) as etapas aoi, scene-selection, lst e write-outputs e o total. Registrar em log e no resumo as contagens (cenas candidatas, cenas elegíveis, pixels da janela, pixels válidos). Sem limite de tempo obrigatório."
    on_violation: Não se aplica.
    source: NFR5, NFR7
  - id: BR4.6
    statement: A LST é reproduzível.
    category: constraint
    applies_to: LstCalculator, LandsatSceneSelector
    trigger: Duas execuções com a mesma cena e os mesmos parâmetros.
    logic: "Cálculo em precisão dupla, sem aleatoriedade e sem dependência da ordem de leitura. O raster de LST, as estatísticas e mask_summary são idênticos. run_id e tempos são os únicos campos que variam."
    on_violation: Teste de reprodutibilidade falha.
    source: NFR1
  - id: BR4.7
    statement: Toda fonte externa e todo cálculo local têm procedência.
    category: policy
    applies_to: RunContext
    trigger: Cada consulta ao catálogo, leitura de ativo e cálculo.
    logic: "Registrar ProvenanceEntry com etapa, tipo de fonte, nome, referência sanitizada e horário UTC."
    on_violation: Não se aplica.
    source: NFR2
  - id: BR4.8
    statement: Dependência externa indisponível é documentada e nunca substituída.
    category: policy
    applies_to: PipelineCli, RunContext
    trigger: Servidor, cliente direto, credencial ou conjunto de dados indisponível.
    logic: "THEN registrar DependencyStatus(available=false) com detalhe sanitizado, falhar a etapa nomeando a dependência e não usar dados simulados nem outra fonte."
    on_violation: Código de saída 1.
    source: FR9.6
  - id: BR4.9
    statement: U1 entrega a base de qualidade do projeto.
    category: constraint
    applies_to: PipelineCli
    trigger: Primeira entrega de código.
    logic: "U1 entrega a configuração de testes com piso de 80 por cento de cobertura de linhas em src (a execução falha abaixo disso), Black e Ruff em pre-commit e em CI, e .gitignore de rasters, extrações brutas, saídas e .env."
    on_violation: CI falha.
    source: NFR4, NFR8
  - id: BR4.10
    statement: Toda escrita de arquivo é atômica.
    category: constraint
    applies_to: OutputWriter, LstCalculator
    trigger: Gravação de PNG, resumo e raster local.
    logic: "Escrever em arquivo temporário no mesmo diretório e renomear. Em falha, remover o temporário e manter o arquivo bom anterior. Nunca deixar arquivo parcial."
    on_violation: PipelineStageError(stage=write-outputs); sem falso sucesso.
    source: FR9.3

  # BR5: Desfecho e saídas do corte (PipelineCli e OutputWriter)
  - id: BR5.1
    statement: O PipelineCli é o único dono do desfecho.
    category: policy
    applies_to: PipelineCli
    trigger: Fim de cada etapa e fim da execução.
    logic: "Derivar um só ExecutionOutcome por execução, na precedência invalid_input, stage_error, no_valid_pixels, skeleton_completed. O OutputWriter recebe o desfecho pronto, só grava arquivos e devolve WriteResult."
    on_violation: Não se aplica.
    source: ADR-010
  - id: BR5.2
    statement: Os códigos de saída são fixos e documentados.
    category: policy
    applies_to: PipelineCli
    trigger: Fim da execução.
    logic: "0 sucesso; 1 falha de etapa (inclui nenhum pixel válido); 2 uso inválido ou área inválida; 3 reservado à execução parcial de U5. Documentados no --help e no README e cobertos por teste."
    on_violation: Não se aplica.
    source: FR8.5
  - id: BR5.3
    statement: O PNG de temperatura tem legenda e unidade.
    category: policy
    applies_to: OutputWriter
    trigger: statistics_available verdadeiro.
    logic: "Gravar lst_temperature.png (1200 por 900 pixels): mapa de cores contínuo, pixels mascarados transparentes, barra de legenda rotulada LST (°C), título com scene_id e data de aquisição e rodapé com o bbox em WGS84 e o run_id (também gravado nos metadados do PNG)."
    on_violation: Não se aplica. Sem pixel válido o PNG não é gerado (BR5.5).
    source: FR3.4, NFR6
  - id: BR5.4
    statement: O resumo de execução traz os campos do corte.
    category: policy
    applies_to: OutputWriter
    trigger: Fim da execução, com área resolvida.
    logic: "Gravar run_summary.md em Markdown com exatamente os campos de ExecutionSummary: summary_id, run_id, area_bbox, scene_id, data de aquisição, data de referência, as duas janelas e selected_window, cobertura de nuvens, valid_pixel_count, statistics_available, mask_summary, LST mínima, média e máxima em °C (ou indisponíveis), step_timings e total_duration_seconds, a política efetiva de timeout e tentativas, files, detail_status, failure_stage e failure_message (quando houver) e method_note (BR3.13). Campo sem valor aparece como indisponível."
    on_violation: O corte falha se algum arquivo ou campo faltar.
    source: FR3.4, FR8.5, NFR7
  - id: BR5.5
    statement: Sem pixel válido, só o resumo é gravado e a execução falha.
    category: policy
    applies_to: PipelineCli, OutputWriter
    trigger: valid_pixel_count igual a 0.
    logic: "THEN gravar o resumo com as estatísticas marcadas como indisponíveis, não gerar o PNG, remover de forma atômica um lst_temperature.png deixado por execução anterior (para que ele não seja lido como resultado desta), usar detail_status=no_valid_pixels e sair com código 1."
    on_violation: Não se aplica.
    source: FR3.5
  - id: BR5.6
    statement: Falha de etapa após a área resolvida também grava um resumo.
    category: policy
    applies_to: PipelineCli, OutputWriter
    trigger: PipelineStageError depois de a área ser validada.
    logic: "THEN criar o diretório de saída, remover de forma atômica um lst_temperature.png de execução anterior, gravar run_summary.md com os campos já conhecidos (campos desconhecidos como indisponíveis), a etapa que falhou e a mensagem sanitizada, e sair com código 1. run.log só existe a partir deste ponto: antes de a área ser validada o log vai apenas para stderr. Uso inválido (invalid_input) não cria diretório nem grava arquivos; a mensagem sai em stderr."
    on_violation: Não se aplica.
    source: FR8.5, FR2.8
  - id: BR5.7
    statement: O corte de U1 tem o desfecho skeleton_completed, já espelhado no contrato aprovado.
    category: policy
    applies_to: PipelineCli
    trigger: PNG e resumo gravados com pixels válidos.
    logic: "THEN category=success, detail_status=skeleton_completed, similarity_status=None, código 0. Esse valor é só do corte de U1; U5 usa os demais. O valor foi acrescentado, por mudança aditiva, a ExecutionOutcome em contract-summary.md (tipo e tabela de desfechos) e registrado em decisions.md."
    on_violation: Não se aplica.
    source: ADR-010
  - id: BR5.8
    statement: O diretório de saída é criado e uma nova execução o sobrescreve com segurança.
    category: constraint
    applies_to: PipelineCli, OutputWriter
    trigger: Início da gravação.
    logic: "Criar o diretório de saída se faltar (padrão ./output) e, nele, um .gitignore com o conteúdo * (de forma atômica, só se não existir), para que nenhuma saída seja commitada por engano, mesmo em um --output-dir personalizado. IF não for possível criar ou gravar (caminho inexistente sem permissão, disco cheio ou somente leitura) THEN falhar nomeando o caminho. Arquivos de execuções anteriores com os mesmos nomes são substituídos de forma atômica (BR4.10)."
    on_violation: PipelineStageError(stage=write-outputs, category=source_unavailable). Código de saída 1.
    source: FR9.3
```

## Resumo das regras

| Grupo | Regras | Tema |
|---|---|---|
| BR1 | BR1.1 a BR1.4 | Área de interesse |
| BR2 | BR2.1 a BR2.8 | Escolha e validação da cena |
| BR3 | BR3.1 a BR3.13 | Cálculo da LST, acesso real aos pixels e limitações |
| BR4 | BR4.1 a BR4.10 | Execução, resiliência, segredos e qualidade |
| BR5 | BR5.1 a BR5.8 | Desfecho, códigos de saída e saídas do corte |
