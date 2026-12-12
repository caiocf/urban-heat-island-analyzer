# Especificação funcional — U1 `u1-skeleton-lst` (Walking skeleton e LST)

## Sources

- `unit-of-work.md` (U1) e `unit-of-work-story-map.md`: histórias US1.1, US2.1, US3.1 e a parte base de US9.1.
- `stories.md`: critérios AC1.1.1 a AC1.1.3, AC2.1.1 a AC2.1.6, AC3.1.1 a AC3.1.5 e AC9.1.1 a AC9.1.6.
- `requirements.md`: FR1 a FR3, FR9.3, FR9.4, FR9.6 e NFR1 a NFR8.
- `components.md` e `contract-summary.md`: contratos C1, C2, C8, C9, C10 e C11, e `decisions.md` (ADR-002, ADR-003, ADR-005, ADR-008, ADR-009, ADR-010).
- `entities.md` e `rules.md` desta pasta (fonte de verdade de dados e de regras). Este arquivo é a fonte de verdade dos fluxos e dos estados.
- Prática da equipe: walking skeleton primeiro, test-after, 80% de cobertura em `src/`, Black e Ruff, segredos em `.env`.

## Escopo

U1 entrega o primeiro corte de ponta a ponta com dados reais do Landsat: valida a área, escolhe a cena, lê os pixels, calcula a LST e grava um PNG de temperatura e um resumo de execução. Não inclui uso do solo, H3, embeddings nem relatório final. U1 também entrega a base reutilizada pelos Units seguintes: a CLI, o `RunContext`, as portas de ferramentas e de raster, a sanitização de segredos e o módulo único de conversão de coordenadas.

## Decisões de projeto a confirmar neste portão

| # | Decisão | Valor proposto | Motivo |
|---|---|---|---|
| D1 | Nomes da CLI | Comando `uhi-analyzer`. Opções: `--bbox OESTE SUL LESTE NORTE`, `--geojson ARQUIVO`, `--reference-date AAAA-MM-DD`, `--config ARQUIVO`, `--output-dir DIRETORIO` (padrão `./output`), `--demo-synthetic` (BR5.9, ADR-011: demonstração local com dados sintéticos rotulados, nunca padrão). `--bbox` e `--geojson` são mutuamente exclusivos. | Fecha a pergunta aberta de C9. U5 acrescenta opções, sem renomear estas. |
| D2 | Códigos de saída | 0 sucesso, 1 falha de etapa (inclui nenhum pixel válido), 2 uso ou área inválidos, 3 reservado à execução parcial de U5. | Fecha C9 e ADR-010. O 2 coincide com o código de erro de argumentos da biblioteca padrão de CLI. |
| D3 | Arquivos do corte | `lst_temperature.png`, `run_summary.md` e `run.log`, em `--output-dir`. Raster de LST local em `<output-dir>/work/<run_id>/`. | Fecha C10 para U1. Resumo em Markdown. |
| D4 | Dono da conversão de coordenadas | U1 entrega um módulo único de CRS (WGS84 para projetado e de volta, do bbox, de pontos e de geometrias). U2 e U3 o importam. A propriedade 2 (ida e volta de CRS) é testada em U1. | Fecha a pergunta aberta de C1 e C3. Respeita o grafo, porque U2 e U3 já dependem de U1. |
| D5 | Adições ao contrato (aprovadas) | `ExecutionOutcome.detail_status` ganha `skeleton_completed`, usado só pelo corte de U1. A porta de leitura de raster ganha `fetch_text`, que o `LstCalculator` usa para baixar o MTL com as credenciais de ADR-008. | O contrato não tinha desfecho de sucesso para um corte sem ilhas nem como baixar o MTL autenticado. São adições que não quebram consumidores. Já espelhadas em `contract-summary.md` e `decisions.md`. |
| D6 | Fórmula da LST | Mono-window na forma de uma banda: temperatura de brilho corrigida pela emissividade do NDVI (BR3.5), sem perfil atmosférico. | O Landsat de nível 1 não traz vapor d'água nem temperatura atmosférica. A forma é a do curso. Uma versão com parâmetros atmosféricos exigiria outra fonte e é mudança de requisito. |
| D7 | Constantes de emissividade | Solo 0,971, vegetação 0,987, limiares de NDVI 0,2 e 0,5 (BR3.4). | Valores usuais para a banda 10. Ficam em constantes nomeadas e são conferidos por teste. |
| D8 | Padrões de timeout e tentativas | 60 s por chamada, 3 tentativas, espera inicial 1 s, fator 2,0, espera máxima 30 s (BR4.2). | Fecha o que AC9.1.4 deixou para a geração de código. Configuráveis e registrados no resumo. |
| D9 | Formato da configuração | Arquivo TOML opcional (`--config`). Precedência: CLI, depois arquivo, depois padrão. Segredos nunca vão para o arquivo. | Legível e com comentários. Os nomes das variáveis de credencial ficam para a validação de acesso real (BR3.12), porque dependem do que o provedor exigir. |

## Fluxo principal do corte

```mermaid
flowchart TD
    A["PipelineCli: cria RunContext, le .env e configuracao"] --> B["AreaOfInterest: resolve e valida a area"]
    B -->|invalida| X2["Saida 2: nada gravado"]
    B --> C["LandsatSceneSelector: busca janela inicial 16 dias"]
    C -->|sem cena elegivel| C2["Busca janela de fallback 30 dias"]
    C --> D["Valida colecao, ativos e coeficientes do MTL"]
    C2 -->|sem cena elegivel| X1["Falha de etapa: resumo gravado, saida 1"]
    C2 --> D
    D -->|item ausente| X1
    D --> E["LstCalculator: valida acesso real com janela de 16x16"]
    E -->|falha de acesso| X1
    E --> F["Le janelas das bandas 10, 4, 5 e QA_PIXEL"]
    F --> G["Mascara, NDVI, emissividade, mono-window, LST em Celsius"]
    G -->|zero pixels validos| X3["Resumo sem estatisticas, sem PNG, saida 1"]
    G --> H["OutputWriter: grava PNG e resumo de forma atomica"]
    H --> I["Saida 0: skeleton_completed"]
```

<!-- Text fallback: o PipelineCli cria o contexto, valida a área (saída 2 se inválida), escolhe a cena na janela de 16 dias e, sem cena, na de 30 dias; valida ativos e coeficientes; valida o acesso real com uma janela mínima; lê as quatro bandas; calcula a LST; sem pixel válido grava só o resumo e sai com 1; com pixels válidos grava o PNG e o resumo e sai com 0. Qualquer falha de etapa grava um resumo e sai com 1. -->

## Fluxos por componente

### F1. AreaOfInterest (US1.1, BR1.x)

1. Ler a área da CLI, depois da configuração, depois usar Denver (BR1.1, BR1.2).
2. Validar valores, intervalos, ordem oeste e leste, norte e sul, tipo de geometria, anéis fechados e ausência de autointersecção (BR1.3).
3. Normalizar a geometria, calcular `bbox` e `area_id` (BR1.4) e devolver `AreaDefinition`.
4. Em qualquer rejeição, parar antes de acessar a rede, sem gravar arquivos, com saída 2 e a mensagem do campo e do motivo.

### F2. LandsatSceneSelector (US2.1, BR2.x)

1. Definir a data de referência e as duas janelas (BR2.1, BR2.2).
2. Buscar por `stac_search_multi` na coleção `landsat-c2l1`, plataformas Landsat 8 e 9, janela inicial; se nenhuma cena elegível, repetir na janela de fallback (BR2.3 a BR2.5).
3. Escolher a cena pela ordem determinística (BR2.4).
4. Validar nos metadados do catálogo a coleção, os ativos e a propriedade de cobertura de nuvens (BR2.7). Item ausente falha nomeando o item. O seletor não baixa nenhum ativo; o conteúdo do MTL é validado por F3.
5. Devolver `SceneSelection` e registrar a procedência (BR4.7).

Escolha de cena (ilustrativo):

```text
candidatas = [c for c in busca(janela) if c.colecao == "landsat-c2l1"
              and c.plataforma in {L8, L9} and c.nuvens < 20
              and cobre(c.geometria, area)]
escolhida = min(candidatas, key=(-aquisicao, nuvens, scene_id))
```

### F3. LstCalculator (US3.1, BR3.x)

1. Sonda de acesso real (BR3.12), antes de qualquer leitura grande: conferir credenciais, baixar o MTL por `fetch_text` com as credenciais do `.env`, validar os coeficientes e montar `CalibrationCoefficients`, e ler uma janela de 16 por 16 pixels da banda 10. Registrar as chaves reais dos ativos e o nome real da propriedade de nuvens.
2. Falha em qualquer passo da sonda para a etapa com a categoria de BR3.12 (autenticação, fonte indisponível ou dado indisponível), sem dados simulados.
3. Calcular a janela de pixels a partir do bbox, no CRS do raster, e ler as bandas 10, 4, 5 e QA_PIXEL na mesma grade (BR3.1).
4. Aplicar a máscara (BR3.6), radiância e temperatura de brilho (BR3.2), NDVI (BR3.3), emissividade (BR3.4) e LST em Celsius (BR3.5).
5. Gravar o raster local de forma atômica, com CRS e resolução preservados (BR3.7, BR4.10).
6. Calcular contagens e estatísticas, ou a indisponibilidade delas (BR3.10, BR3.11), registrar a procedência (BR3.8) e devolver `LstRaster`.

Fórmulas (BR3.2 a BR3.5):

```text
L   = ML*DN + AL                    BT = K2 / ln(K1/L + 1)          (K)
rho = max(0, (MULT*DN + ADD) / sin(sol))    NDVI = (nir - red) / (nir + red)
lambda = 10.895e-6 m,  rho_c = 1.438e-2 m*K
LST_K = BT / (1 + (lambda*BT/rho_c) * ln(emissividade)),  LST_C = LST_K - 273.15
```

### F4. OutputWriter do corte (US3.1, BR5.x)

1. Receber `LstRaster`, `SceneSelection` (ou ausente), `ExecutionOutcome` e `RunContext`.
2. Com pixels válidos, gravar `lst_temperature.png` e `run_summary.md` (BR5.3, BR5.4). Sem pixels válidos, gravar só o resumo (BR5.5).
3. Em falha de etapa depois da área resolvida, gravar só o resumo com a etapa que falhou (BR5.6).
4. Gravar tudo de forma atômica e devolver `WriteResult` (BR4.10). Nunca decidir o código de saída.

### F5. PipelineCli e RunContext (US9.1 base, BR4.x e BR5.x)

1. Criar o `RunContext` (run_id, política efetiva, redação, portas) (BR4.1 a BR4.4).
2. Chamar as etapas na ordem F1, F2, F3, F4, medindo cada uma (BR4.5).
3. Converter o resultado de cada etapa em `ExecutionOutcome` pela precedência de BR5.1 e sair com o código de BR5.2.

## Limitações científicas do cálculo simplificado (BR3.13)

- **Sem correção atmosférica:** o Landsat de nível 1 não traz vapor d'água nem temperatura atmosférica. A LST é a temperatura de brilho corrigida só pela emissividade, e tende a subestimar a temperatura real. Vale para comparar áreas da mesma cena, não como temperatura absoluta calibrada.
- **Refletância do topo da atmosfera:** o NDVI não usa refletância de superfície. Refletância negativa (água escura) é levada a 0 só no NDVI e contada em `counts.reflectance_clamped`.
- **Emissividade só pelo NDVI:** NDVI negativo recebe 0,991 (água). Sombra e neve também caem aí, e a emissividade é aproximada. Solo e vegetação seguem limiares de NDVI de 0,2 e 0,5, sem classe de superfície impermeável.
- **Saturação:** detectada pelo DN máximo (65535) nas bandas 10, 4 e 5. A banda `QA_RADSAT` não é usada. A sonda de acesso real confirma se isso basta.
- **Sem validação de campo:** nenhuma medida in situ nem produto Level-2 entra no cálculo. Uma comparação com o produto de temperatura de superfície do mesmo local é possível só em desenvolvimento.
- O resumo de execução repete essa nota em todas as execuções (`method_note`).

## Estados do desfecho

| Situação | category | detail_status | Código | Arquivos |
|---|---|---|---|---|
| Uso ou área inválidos | invalid_usage_or_area | invalid_input | 2 | Nenhum |
| Falha de etapa (cena, acesso, leitura, escrita) | stage_failure | stage_error | 1 | `run_summary.md` e `run.log` quando a área já estava resolvida |

Para uso ou área inválidos (código 2) nenhum diretório nem arquivo é criado, inclusive `run.log`; a mensagem sai em stderr (BR5.6).
| Nenhum pixel válido | stage_failure | no_valid_pixels | 1 | `run_summary.md` com estatísticas indisponíveis, sem PNG |
| Corte concluído | success | skeleton_completed | 0 | `lst_temperature.png`, `run_summary.md`, `run.log` |

Precedência quando mais de um se aplica: invalid_input, stage_error, no_valid_pixels, skeleton_completed (BR5.1).

## Casos de borda (varredura dos componentes)

| Superfície | Caso | Tratamento |
|---|---|---|
| Arquivos | Diretório de saída ausente, sem permissão, disco cheio, somente leitura | BR5.8 e BR4.10: cria o diretório, falha nomeando o caminho, mantém o arquivo bom anterior |
| Arquivos | Nome do GeoJSON com espaços ou caracteres não ASCII | Caminho tratado como texto opaco, sem exigir nome simples |
| Formatos | GeoJSON com várias geometrias ou tipo não suportado | BR1.3 rejeita com o campo e o motivo |
| Números | Denominador do NDVI menor ou igual a zero, radiância menor ou igual a zero | BR3.2 e BR3.3 mascaram o pixel, sem NaN nas saídas |
| Números | Zero pixels válidos | BR3.10 e BR5.5: indisponível, nunca zero nem valor inventado |
| Tempo | Data de referência futura, formato inválido | BR2.1: saída 2 |
| Tempo | Janelas | BR2.2: extremos incluídos, em UTC |
| Rede | Catálogo ou raster lento, fora do ar, resposta inesperada | BR4.2 e BR4.8: timeout, tentativas, falha nomeando a dependência |
| Rede | Arquivo pequeno demais para ser raster (falha vista na validação) | BR3.12: falha de autenticação ou fonte, com a ação sugerida |
| Segredos | Credencial em URL assinada, cabeçalho ou texto de erro | BR4.3: nunca aparece em log, exceção, resumo ou metadado |
| Coleção | Produto já processado como LST | BR3.9: configuração recusada, sem calibração de DN |

## Entidades e regras (visões derivadas)

```mermaid
erDiagram
    AreaDefinition ||--o{ SceneSelection : "area_id"
    SceneSelection ||--|| CalibrationCoefficients : "MTL"
    SceneSelection ||--o{ LstRaster : "scene_id"
    RunRecord ||--o{ ProvenanceEntry : "contem"
    ExecutionSummary }o--|| LstRaster : "estatisticas"
    ExecutionSummary }o--|| SceneSelection : "scene_id"
    ExecutionSummary }o--|| RunRecord : "run_id"
```

<!-- Text fallback: uma AreaDefinition tem várias SceneSelection; cada cena tem um CalibrationCoefficients extraído do MTL e gera LstRaster; RunRecord contém ProvenanceEntry; ExecutionSummary referencia LstRaster, SceneSelection e RunRecord. -->

| Regra | Resumo | Histórias |
|---|---|---|
| BR1.1 a BR1.4 | Área padrão, fontes, validação e identificador | US1.1 |
| BR2.1 a BR2.8 | Referência, janelas, elegibilidade, ordem, fallback, falha, validação, registro | US2.1 |
| BR3.1 a BR3.13 | Leitura, radiância, NDVI, emissividade, LST, máscara, georreferência, procedência, produto DN, sem pixel, estatísticas, acesso real, limitações | US3.1 |
| BR4.1 a BR4.10 | run_id, timeout e tentativas, segredos, portas, tempos, reprodutibilidade, procedência, dependências, qualidade, escrita atômica | US9.1 |
| BR5.1 a BR5.8 | Desfecho, códigos, PNG, resumo, sem pixel, falha, skeleton_completed, diretório de saída | US3.1, US9.1 |

Histórias implementadas por este Unit: US1.1, US2.1, US3.1 e a parte base de US9.1. A parte de US9.1 que fica em U5 (relatório final, política efetiva no relatório e comportamento com dependência de embeddings) consta em `traceability.json` apenas onde U1 a cobre.

## Estratégia de testes de U1 (test-after, 80% de cobertura em `src/`)

| Camada | Testes |
|---|---|
| AreaOfInterest | Unitários com bbox e GeoJSON válidos e cada rejeição de BR1.3 |
| LandsatSceneSelector | Catálogo simulado só em teste: janelas, elegibilidade, desempate, fallback, sem cena, item ausente |
| LstCalculator | Fixtures determinísticas de DN e coeficientes; valor de referência da fórmula com lambda em metros (BT 300 K e emissividade 0,98 dão cerca de 301,4 K); máscara por motivo com `mask_summary` somando o total de pixels; refletância negativa; NDVI com soma zero; água, solo e vegetação; saturação; zero pixels válidos; produto não DN |
| RunContext | Política de tentativas e tempos; mascaramento de segredos em exceção, log, resumo e metadados |
| OutputWriter e PipelineCli | PNG e resumo, escrita atômica, códigos de saída 0, 1 e 2, desfecho por precedência |
| Propriedades (Hypothesis) | Propriedade 3: NDVI entre -1,0 e 1,0 para refletâncias finitas, não negativas e denominador positivo. Propriedade 2: ida e volta de CRS (EPSG:4326, UTM e de volta, tolerância 1e-8 grau, ordem de eixos preservada). Reprodutibilidade da LST (BR4.6). 100 exemplos por propriedade. |
| Integração real | Um teste marcado, fora da suíte padrão, lê uma janela mínima real do Landsat (BR3.12) e roda o corte sobre `--bbox -105.00 39.74 -104.96 39.78` (0,04 por 0,04 grau). Exige credenciais do `.env`. |

## Ordem recomendada de construção (acesso real primeiro)

1. Estrutura do pacote, `pyproject`, `.gitignore`, `.env.example`, configuração de testes, Black, Ruff e CI (BR4.9).
2. `RunContext`, redação de segredos, política de tentativas e portas (BR4.1 a BR4.4).
3. Sonda de acesso real (BR3.12): busca STAC de uma cena, confirmação das chaves reais dos ativos e do nome da propriedade de nuvens, download autenticado do MTL com validação dos coeficientes e leitura de uma janela de 16 por 16 pixels da banda 10. Se falhar, parar e mostrar o resultado antes de escrever o restante do cálculo.
4. `AreaOfInterest`, `LandsatSceneSelector` e o módulo de CRS.
5. `LstCalculator` e `OutputWriter`, `PipelineCli` mínimo e o teste de integração real.

## Assumptions & Open Questions

- **Aberta, OQ1:** o acesso autenticado aos pixels e ao MTL do USGS ainda não foi validado (a leitura de teste falhou com "asset is too small to be a valid TIFF"). BR3.12 e o passo 3 acima tratam isso primeiro. As chaves reais dos ativos e o nome da propriedade de nuvens também só são confirmados por essa sonda. O corte só pode declarar sucesso de ponta a ponta depois dessa validação, e nenhum dado é simulado.
- [assumption] Os nomes das variáveis de credencial do `.env` serão fixados na sonda de acesso real, com o provedor que a validação confirmar. `.env.example` documenta apenas os nomes.
- [assumption] Os valores D6 e D7 (fórmula e constantes) seguem a prática usual para a banda 10 e podem ser ajustados por você. Uma conferência de plausibilidade contra um produto de temperatura de superfície do mesmo local, só em desenvolvimento, é possível, mas não é requisito.
- [assumption] A janela de pixels de uma área grande, como Denver inteira, cabe em memória (cerca de 1.140 por 1.110 pixels, 1,3 milhão, a 30 m). Não há limite de tamanho de área no corte; o pico de memória é medido e registrado como objetivo (NFR5.4).
- D5 (as duas adições ao contrato) foi aprovada pela pessoa e já está espelhada nos documentos de Contract Design e Domain Design.
