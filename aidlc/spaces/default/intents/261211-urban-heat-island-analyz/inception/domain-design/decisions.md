# Decisões de Arquitetura — Urban Heat Island Analyzer

## Sources

- [Q1] a [Q4]: respostas em `domain-design-questions.md`.
- [feedback] Aprovações da pessoa: ADR-004 para pedidos limitados de OpenStreetMap e filtro de camadas, sujeito à validação real da fonte; ADR-007; ADR-008 com credenciais gerenciadas com segurança; ADR-009 e a arquitetura híbrida; o comportamento de OQ5 (ADR-010); e o comportamento do skeleton sem pixel válido.
- Validação das ferramentas MCP em `components.md` (achados A1 a A5) e a comparação com o curso em `design.md`.
- Requisitos aprovados em `requirements.md` e histórias em `stories.md`.

Os ADRs 001 a 010 estão **Accepted**. O ADR-009 (arquitetura híbrida, com o cálculo em massa local) foi aprovado explicitamente pela pessoa no portão de Domain Design. O ADR-010 registra o comportamento aprovado para OQ5 (execução parcial quando uma dependência de embeddings falha). A disponibilidade do acesso ao Landsat, do Clay v1.5 e de uma base global de embeddings continua sendo pré-requisito técnico de validação (OQ1 e OQ2), a ser priorizado nas etapas de construção correspondentes.

Adendo de Functional Design de U1 (2026-12-11, aprovado pela pessoa): duas adições aditivas aos contratos, sem mudar nenhum ADR. `ExecutionOutcome.detail_status` ganha `skeleton_completed` (só o corte de U1). A porta de leitura de raster ganha `fetch_text`, usada pelo `LstCalculator` para baixar o MTL com as credenciais de ADR-008.

**ADR-011 (2026-12-11, aprovado pela pessoa): validação externa adiada e modo de demonstração sintética.**
- **Status:** Accepted. Emenda parcial a ADR-003, ADR-007, ADR-008 e ADR-010 e ao FR9.6, sem remover nenhuma integração real.
- **Contexto:** a sonda de acesso real do USGS falhou por falta de credencial (HTTP 302 para o login). A pessoa quer concluir toda a implementação sem ficar bloqueada por credenciais ou serviços externos.
- **Decisão:** (1) a validação real do acesso ao Landsat (OQ1), do OpenStreetMap (ADR-004), dos servidores MCP e do Clay v1.5 com uma base global (OQ2) é **adiada** para a etapa final de testes de integração, e cada uma continua implementada e configurável; (2) os testes automatizados usam mocks, fixtures e dados sintéticos só em teste; (3) existe um **modo de demonstração sintética local** (`--demo-synthetic`), ativado só por opção explícita, nunca por padrão nem como fallback de falha; (4) toda saída desse modo é rotulada `SINTÉTICO, NÃO É OBSERVAÇÃO DE SATÉLITE` (título e rodapé do PNG, `data_origin: synthetic` em resumos, GeoJSON e relatório, `scene_id` `SYNTHETIC-DEMO`, procedência e nome da base `SYNTHETIC-DEMO`); (5) um teste de integração adiado aparece como `skipped` com o motivo e nunca como aprovado; (6) a aceitação do walking skeleton com dados reais (NFR4.4) e o piso de validação de OQ1 e OQ2 passam a ser critérios da etapa final de integração.
- **Consequências:** a execução real continua sem dados simulados e sem troca de modelo (FR9.6, FR7.7): na execução real, dependência indisponível segue falhando nomeando a dependência. Resultados do modo sintético, inclusive embeddings e correspondências de similaridade sintéticos, só existem nesse modo, rotulados, e nunca são apresentados como observação real. Nenhuma operação de nuvem paga é executada.
- **Alternativas rejeitadas:** usar o modo sintético como fallback automático (confundiria dado real com sintético); remover as integrações reais (contraria os requisitos aprovados).

---

## ADR-001: CLI Python local e modular, com dez componentes

### Status
Accepted

### Context
Os requisitos pedem uma CLI local de usuário único, sem nuvem e sem API REST (FR8.7). A pessoa escolheu em [Q1] um componente por etapa do pipeline, mais o `MitigationAdvisor` de [Q4], para separar responsabilidades, testar de forma independente e rastrear as histórias. A área padrão de Denver cabe em uma única máquina.

### Decision
Construir um único programa Python modular, com dez componentes: `PipelineCli`, `AreaOfInterest`, `LandsatSceneSelector`, `LstCalculator`, `LandCoverProvider`, `HeatIslandDetector`, `SimilaritySearch`, `MitigationAdvisor`, `OutputWriter` e `RunContext`. A implantação (um pacote, um processo) é decidida em Units Generation. Não há microsserviços, filas, bancos de dados nem infraestrutura de nuvem.

### Consequences
- Positivas: um bloco por história de etapa, testes sem rede para a matemática, rastreabilidade direta e nenhuma operação a manter.
- Negativas: um único processo, sem escala independente por etapa (sem necessidade nesta fase).
- Neutras: dez blocos exigem disciplina de dependências (ADR-002).

### Alternatives Rejected
- Seis componentes mais grossos (`Ingestion`, `Analysis`): menos blocos, mas misturam várias histórias e dificultam testes e rastreabilidade.
- Microsserviços ou arquitetura orientada a eventos: complexidade operacional sem benefício para uma CLI de usuário único.

---

## ADR-002: O PipelineCli orquestra e as etapas só dependem do RunContext

### Status
Accepted

### Context
Dez componentes podem formar ciclos se as etapas se chamarem entre si. As histórias exigem dependências em uma só direção.

### Decision
Só o `PipelineCli` chama as etapas e passa os resultados entre elas como valores (entidades). Cada etapa depende apenas do `RunContext`, e `MitigationAdvisor` e `RunContext` não dependem de nenhum componente. O grafo é acíclico. A grade de pixels da LST viaja de `LstCalculator` para `HeatIslandDetector` e `OutputWriter` por referência (`LstRaster.pixel_grid_ref`), um raster local da execução, e não por cópia dentro do valor.

### Consequences
- Positivas: cada etapa é testável com valores de entrada fixos e sem chamar as vizinhas; a ordem do pipeline fica num só lugar.
- Negativas: o `PipelineCli` conhece todas as etapas e cresce com o pipeline.
- Neutras: o primeiro corte (walking skeleton) é só um subconjunto de etapas chamado pelo `PipelineCli`; o raster local fica na pasta de trabalho da execução e não entra no git.

### Alternatives Rejected
- Etapas encadeadas por chamada direta: criam acoplamento e dificultam o corte do skeleton.
- Barramento de eventos entre etapas: indireção desnecessária para uma execução sequencial local.
- Passar todos os pixels dentro do valor: valores enormes entre etapas, sem ganho.

---

## ADR-003: Acesso externo por portas, com cliente MCP próprio da aplicação

### Status
Accepted

### Context
[Q2] pede integração MCP em execução por um cliente MCP dedicado, independente do Kiro IDE, seguindo a arquitetura do curso com os oito servidores. Os servidores MCP conectados ao Kiro servem a quem desenvolve; a CLI em execução não herda essa conexão. A validação em desenvolvimento confirmou os nomes das ferramentas e os esquemas de entrada publicados pelos servidores. O comportamento real foi verificado só em algumas chamadas de leitura (ver `components.md`), e o identificador do modelo Clay v1.5 em `embed_tile` ainda não foi confirmado (achado A5).

### Decision
Cada integração externa fica atrás de uma interface (porta) do componente que a usa. A implementação preferida chama os servidores MCP por um cliente MCP próprio da aplicação, criado pelo `RunContext`. STAC e Overpass podem ter uma implementação de cliente direto, escolhida por configuração e só por ela. A leitura direta de GeoTIFF autenticado é a única exceção adicional (ADR-008). Para embeddings, não há alternativa além do Clay v1.5 e de uma base global compatível. Dados simulados, embeddings substitutos e modelos alternativos nunca entram, nem por padrão nem por fallback silencioso. Uso de MCP em desenvolvimento (exploração, validação) e em execução ficam separados conforme a tabela de `components.md`.

### Consequences
- Positivas: segue o curso, cada integração é trocável por configuração e testada com respostas gravadas.
- Negativas: a aplicação ganha uma dependência de cliente MCP e precisa tratar erros do servidor (validação, rede, autenticação).
- Neutras: o trabalho em massa segue o ADR-009 e a leitura de pixels autenticados segue o ADR-008.

### Alternatives Rejected
- Só clientes diretos: foge da arquitetura do curso e dos servidores já instalados.
- Só servidores MCP, sem alternativa direta: sem saída quando um servidor público falha, como aconteceu com `overpass-api.de` na validação.

---

## ADR-004: Pedidos limitados de OpenStreetMap, com divisão da área e filtro de camadas

### Status
Accepted, sujeito à validação real da fonte.

### Context
`vector_features` recusa pedidos acima do limite de feições (2.000 por padrão) e acima do limite de área (2.500 km2 por padrão). Uma caixa de 0,01 grau no centro de Denver devolveu 36.011 feições sem filtro, e a chamada com a camada `building` falhou na fonte `overpass-api.de` após 3 tentativas. A área padrão tem cerca de 1.100 km2. Ainda não se sabe, por camada, quantas feições cada parte menor devolve nem quão estável é a fonte.

### Decision
O `LandCoverProvider` recupera os dados do OpenStreetMap em pedidos limitados: divide a área em partes menores, pede por camada (uso do solo e edificações separadas) e junta os resultados, respeitando os limites configurados do servidor. O tamanho das partes, os nomes das camadas e a estratégia de junção serão confirmados com a fonte real antes da implementação, e a estratégia só vale depois dessa validação.

Os dados exigidos nunca são descartados em silêncio:
- uma parte só conta como completa quando o servidor responde sem erro de limite; uma parte recusada é dividida de novo, e uma que não puder ser recuperada faz a etapa falhar nomeando a parte;
- o limite de feições não é aumentado para esconder um corte;
- a contagem de feições por parte e por camada e o estado de completude ficam registrados (`LandCoverLayer.tile_log` e `completeness_status`) e vão para o relatório;
- feições que cruzam a borda das partes são deduplicadas.

Ordem de grandeza (estimativa, a validar): a validação registrou 36.011 feições sem filtro em cerca de 1 km2 no centro, contra o limite padrão de 2.000, e a área padrão tem cerca de 1.100 km2. Mesmo por camada, isso aponta de centenas a alguns milhares de chamadas por camada, nas partes mais densas. Esse volume é de recuperação de dados, não de processamento por pixel, e é aceitável só se a validação mostrar contagens e estabilidade compatíveis.

Regra de adoção da alternativa direta: se a validação real mostrar que o caminho por `geo-vector` precisa de mais chamadas por camada do que o teto configurado (valor definido em NFR Requirements) ou falha de forma recorrente, a Overpass API direta passa a ser a configuração principal para essa camada. A troca do padrão é feita por configuração explícita e registrada no relatório. Quando a fonte falhar, a etapa falha com mensagem que a nomeia, sem dados simulados. A reprojeção e a validação de geometrias em execução rodam localmente (ADR-009), e `geo-ops` serve para conferir amostras em desenvolvimento.

### Consequences
- Positivas: o requisito de edificações e uso do solo (FR4.1, FR4.2) fica viável sem estourar os limites do servidor e sem perda silenciosa de dados.
- Negativas: mais chamadas e uma etapa de junção; edificações duplicadas na borda das partes precisam de tratamento; a fonte pública pode ser lenta ou instável.
- Neutras: a validação pode mudar o tamanho das partes ou levar à alternativa direta.

### Alternatives Rejected
- Um pedido único para a área inteira: contradiz os limites observados.
- Relaxar os limites do servidor sem validar: pode derrubar a fonte pública e não resolve a instabilidade.

---

## ADR-005: RunContext compartilhado e explícito, origem do run_id

### Status
Accepted

### Context
[Q3] pede centralizar configuração, timeouts, tentativas, métricas, log e procedência, sem estado global mutável. US9.1 exige política configurável (tempo limite, máximo de tentativas, espera inicial, fator de crescimento, espera máxima) e valores efetivos no relatório. Resumo de execução e relatório precisam de um identificador de execução comum.

### Decision
Um `RunContext` criado pelo `PipelineCli` e passado como parâmetro a cada etapa. Ele guarda a configuração efetiva, a política de timeout e tentativas, os tempos por etapa, as contagens, a procedência e o status de cada dependência externa, cria a porta de acesso às ferramentas e gera o `run_id` ao nascer (`RunRecord.run_id`). `ExecutionSummary` e `RunReport` apenas repetem o `run_id`, e cada um tem o seu próprio identificador. Não há objeto global mutável.

### Consequences
- Positivas: um único lugar para as preocupações transversais e para a identidade da execução; testes substituem o contexto por um falso.
- Negativas: todas as etapas dependem dele; um `RunContext` grande demais mistura papéis.
- Neutras: se crescer, a política de tentativas e a porta de ferramentas podem virar partes internas sem mudar os componentes.

### Alternatives Rejected
- Cada componente com a sua configuração e tempos: repete lógica e dificulta o relatório único.
- Singleton global: estado mutável oculto, contra [Q3].
- Cada saída gerar o seu `run_id`: identificadores divergentes para a mesma execução.

---

## ADR-006: MitigationAdvisor separado, com regras determinísticas

### Status
Accepted

### Context
[Q4] pede um componente próprio com regras independentes da geração do relatório e de arquivos, baseadas na cobertura do solo dominante, sem afirmar redução de temperatura (AC8.1.3).

### Decision
Um `MitigationAdvisor` puro: recebe a ilha com suas classes de cobertura e devolve sugestões a partir de uma tabela de regras, cada uma com a ilha, a classe e a participação em área que a motivou. Sem informação de cobertura, devolve a indicação de que não há base. Nunca emite estimativa de redução de temperatura.

### Consequences
- Positivas: regras testáveis sem arquivos, evolução independente do formato do relatório.
- Negativas: um componente a mais.
- Neutras: o conteúdo da tabela de regras é definido em Functional Design.

### Alternatives Rejected
- Dentro do `OutputWriter`: menos um bloco, mas mistura regra de negócio com gravação e exige arquivos nos testes.

---

## ADR-007: Nunca afirmar busca de similaridade global sem uma base global compatível verificada

### Status
Accepted

### Context
A validação mostrou que `search_embeddings` só busca o que está armazenado e devolve lista vazia sem nada armazenado. `lookup_embeddings` entrega embeddings Clay v1.5 do Sentinel-2 por localização, só de junho de 2024 e junho de 2025, até 50 por chamada. Uma busca de similaridade global exige uma base com vetores de muitos lugares do mundo, e nada na instalação a fornece pronta. As ilhas de calor vêm de uma cena Landsat recente, e a comparação com vetores do Sentinel-2 de outras datas precisa de verificação de compatibilidade (FR7.6). A disponibilidade do Clay v1.5 e de uma base global compatível não foi validada.

### Decision
O `SimilaritySearch` valida antes de usar: a versão Clay v1.5, a dimensão do vetor, o sensor e a resolução de entrada, o período dos dados e se a base armazenada é global. O sistema nunca afirma ter feito busca de similaridade global sem uma base global compatível verificada. Se a base não for global e compatível, ele documenta a limitação, informa a pessoa e não troca de modelo, não fabrica vetores e não usa dados simulados. Uma consulta de embeddings por localização nunca conta como busca global sem verificação (FR7.10). Povoar a base global só entra mediante a aprovação da pessoa como mudança de escopo, com os requisitos e as histórias ajustados. A entrega parcial e o código de saída nesse caso seguem o ADR-010.

### Consequences
- Positivas: honestidade sobre o que a busca realmente comparou.
- Negativas: sem uma base global pronta, US7.1 não entrega correspondências até a pessoa decidir como obtê-la.
- Neutras: depende de OQ2, ainda em aberto como validação técnica; a execução parcial segue o ADR-010.

### Alternatives Rejected
- Povoar a base automaticamente com cidades escolhidas por nós: acrescenta escopo sem aprovação.
- Tratar `lookup_embeddings` como se fosse busca global: vedado por FR7.10.
- Trocar para outro modelo de embeddings: vedado por FR7.7 e FR9.6.

---

## ADR-008: Leitura direta de GeoTIFF autenticado, configurada explicitamente

### Status
Accepted

### Context
O catálogo USGS tem a coleção `landsat-c2l1` com a banda 10, as bandas para NDVI, a banda de qualidade e a calibração (`MTL.json`) para Landsat 8 e 9. O Planetary Computer não tem Landsat 8 e 9 de nível 1. A leitura da banda 10 da cena do USGS por `geo-raster` falhou com "asset is too small to be a valid TIFF", o que indica que o endereço não é aberto sem autenticação. [Q2] permitia alternativa direta só para STAC e Overpass.

### Decision
Definir a leitura de raster como porta do `LstCalculator`, com a implementação por `geo-raster` como preferida e uma implementação de leitura direta de GeoTIFF (COG), ativada só por configuração explícita, para ativos que exijam autenticação. As credenciais vêm de variáveis de ambiente de um arquivo `.env` fora do git, são lidas só pelo `RunContext`, nunca vão para log, relatório, resumo, mensagem de erro nem arquivo versionado, e `.env.example` documenta apenas os nomes das variáveis. Os dados continuam sendo os reais do Landsat nível 1. Não se usa produto de LST pronto no lugar do cálculo mono-window e nada é simulado.

### Consequences
- Positivas: o walking skeleton fica viável com dados reais autenticados.
- Negativas: abre uma exceção a [Q2] (alternativa direta para raster) e depende de credenciais USGS que a pessoa precisa ter.
- Neutras: a leitura direta ainda precisa ser validada na prática com as credenciais reais.

### Alternatives Rejected
- Usar o produto Level-2 de temperatura de superfície no lugar do mono-window: contradiz FR3 e Q3 e só mudaria com uma alteração de requisitos aprovada por você.
- Dados simulados ou de outra fonte sem Landsat nível 1: vedado por FR9.6.

---

## ADR-009: Cálculo em massa local, MCP para descoberta, consultas limitadas, embeddings e conferência

### Status
Accepted. Aprovado explicitamente pela pessoa no portão de Domain Design.

### Context
A validação mostrou limites que tornam impraticável fazer o trabalho em massa por MCP: `index_cell` aceita um ponto por chamada, `overlay`, `spatial_join` e `zonal_statistics` recebem GeoJSON inline, e a área padrão tem cerca de 1.100 km2, com milhões de pixels a 30 m e milhares de células H3 de resolução 9. O curso usa essas ferramentas em cada etapa (ver `design.md`), mas o desempenho delas nesse volume não foi validado. A sua aprovação do ADR-004 cobriu só os pedidos limitados de OpenStreetMap, e não esta decisão.

### Decision
Arquitetura híbrida. Usar os servidores MCP para integrações externas, descoberta de dados e operações geoespaciais adequadas: descoberta de coleções e cenas, recuperação limitada de dados vetoriais, embeddings e busca de similaridade. Usar processamento local em Python para os cálculos em larga escala: a matemática de pixels (LST), a agregação H3, a classificação espacial de cobertura, o agrupamento por adjacência H3 e o ranking. Manter as ferramentas MCP em tempo de desenvolvimento para validar e conferir por amostragem as saídas locais (por exemplo, índices H3 com `index_cell`). Evitar milhões de chamadas MCP individuais para processar pixels. O método de detecção aprovado (adjacência H3, FR5.4) e o processamento Landsat de nível 1 aprovado (FR3) não mudam; a arquitetura e a matriz originais do curso permanecem como referência educacional em `design.md`, com as diferenças documentadas.

### Consequences
- Positivas: desempenho previsível, matemática testável com fixtures, sem milhões de chamadas MCP.
- Negativas: parte do que o curso faz por servidor roda em bibliotecas locais, o que é um desvio da leitura mais literal do curso.
- Neutras: a escolha das bibliotecas locais é feita em Units Generation e NFR Design.

### Alternatives Rejected
- Tudo por MCP, como no curso: não validado nesse volume e contraditório com os limites observados.
- Tudo local, sem MCP: perde a arquitetura do curso e a conferência pelos servidores.

---

## ADR-010: Execução parcial quando uma dependência de embeddings falha (resolve OQ5)

### Status
Accepted. Comportamento aprovado pela pessoa no portão de Domain Design.

### Context
OQ5 perguntava o que a execução entrega, e com qual código de saída, quando o Clay v1.5, o servidor de embeddings ou a base global de embeddings falham ou não existem. A análise de similaridade é a última etapa do pipeline e as demais saídas (polígonos das ilhas, mapa de calor H3, PNG, sugestões de mitigação) não dependem dela.

### Decision
Quando uma dependência de embeddings falha:
- o pipeline preserva todas as saídas geoespaciais já geradas com sucesso;
- o relatório indica de forma clara que a análise de similaridade está incompleta (`RunReport.similarity_status` igual a incompleta, com o motivo e a dependência que falhou);
- o programa termina com um código de saída documentado e diferente de zero, reservado à execução parcial e distinto do código de falha total; os valores exatos são definidos em Functional Design e documentados no `--help` da CLI e no README;
- nunca se fabricam embeddings nem resultados de similaridade, não se troca de modelo e não se usam dados simulados.

A falha de uma etapa anterior à similaridade continua sendo falha total (código diferente de zero, mensagem que nomeia a etapa). A disponibilidade do acesso ao Landsat, do Clay v1.5 e de uma base global de embeddings continua sendo pré-requisito técnico de validação (OQ1 e OQ2), priorizado nas etapas de construção correspondentes.

### Consequences
- Positivas: a pessoa não perde as saídas geoespaciais por causa de uma dependência externa instável; o estado incompleto é explícito.
- Negativas: a CLI passa a ter ao menos três desfechos (sucesso, parcial, falha); quem automatizar a CLI precisa tratar o código parcial.
- Neutras: a lista final de códigos de saída é definida em Functional Design.

### Alternatives Rejected
- Falhar tudo e descartar as saídas: perde trabalho válido.
- Sair com código zero e só avisar no relatório: esconde o estado incompleto de quem automatiza a CLI.
- Preencher a similaridade com resultados de outra fonte ou modelo: vedado por FR7.7 e FR9.6.
