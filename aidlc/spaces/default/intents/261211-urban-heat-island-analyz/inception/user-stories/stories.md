# User Stories — Urban Heat Island Analyzer

## Sources

- [Q1] Duas personas (Ana, analista urbana; Davi, cientista de dados). Detalhes em `personas.md`.
- [Q2] Histórias divididas por etapa do fluxo, na ordem do pipeline.
- [Q3] Uma história por grupo de requisitos (FR1 a FR9); os casos de borda são critérios de aceitação de cada história.
- [Q4] Todas as histórias do curso como Must Have; a validação técnica (OQ1 e OQ2) entra como critério de aceitação e como pré-requisito de implementação; o comportamento de OQ5 foi decidido pela pessoa (ADR-010).
- [feedback] Instruções da pessoa sobre o walking skeleton mensurável, os timeouts e as tentativas configuráveis, o limite de cobertura no CI, a história transversal US9.1 e a referência explícita a OQ5.
- Requisitos aprovados em `requirements.md` e práticas da equipe em `team-practices.md` [memory:M1].

## Visão geral

Nove histórias seguem o pipeline geoespacial. Nenhuma funcionalidade foi acrescentada além dos requisitos aprovados e da definição do walking skeleton pedida pela pessoa. Os sete requisitos do curso permanecem obrigatórios. Dependências técnicas ainda não resolvidas (OQ1 e OQ2) são pré-requisitos de implementação das histórias que dependem delas, e não motivo para remover funcionalidade.

| História | Etapa do pipeline | Persona | Prioridade | Requisitos |
|---|---|---|---|---|
| US1.1 | Área de interesse | Ana | Must Have | FR1 |
| US2.1 | Cena Landsat | Davi | Must Have | FR2 |
| US3.1 | Temperatura da superfície (LST) e primeiro corte de ponta a ponta | Davi | Must Have | FR3, NFR6 |
| US4.1 | Dados do OpenStreetMap | Ana | Must Have | FR4.1 a FR4.4, FR4.6 |
| US5.1 | Agregação H3, cobertura do solo por célula e ilhas de calor | Ana | Must Have | FR5, FR4.5, FR4.7, FR4.8, FR9.1, FR9.2, FR9.5 |
| US6.1 | Mapa de calor H3 e PNG | Ana | Must Have | FR6, FR8.3 |
| US7.1 | Embeddings e padrões semelhantes | Ana | Must Have | FR7, FR9.6 |
| US8.1 | CLI, saídas e relatório com mitigação | Ana | Must Have | FR8, FR9.1 |
| US9.1 | Execução local reproduzível e rastreável (transversal) | Davi | Must Have | FR9.3, FR9.4, FR9.6, NFR1 a NFR5, NFR7, NFR8 |

Ordem de dependência, em uma só direção: US1.1 → US2.1 → US3.1 e US1.1 → US4.1; US3.1 e US4.1 → US5.1 → US6.1 → US7.1 → US8.1. US9.1 vale para todas. US4.1 não depende de US5.1.

## Walking skeleton

O primeiro corte de ponta a ponta [memory:M1] usa apenas US1.1, US2.1 e US3.1. Ele não exige clustering, H3 nem embeddings. O corte está pronto quando uma execução local, sobre uma área pequena, cumpre os critérios AC1.1.1 a AC1.1.3, AC2.1.1 a AC2.1.6 e AC3.1.1 a AC3.1.3 e também AC3.1.5, que define as duas saídas do corte: uma visualização de temperatura e um resumo de execução, e o que ocorre quando não há pixel válido. A validação técnica de OQ1 é pré-requisito do corte. As saídas do corte são provisórias: as histórias US6.1 e US8.1 as substituem pelo mapa H3, pelo PNG final e pelo relatório.

"Área pequena" significa um bounding box de até 0,05 grau por 0,05 grau (cerca de 5 km de lado). A pessoa aceitou esse valor como a área inicial do walking skeleton.

## Pendências técnicas e decisões em aberto

Estas pendências vêm de `requirements.md` e permanecem abertas. Elas são pré-requisitos de implementação, e as histórias continuam obrigatórias.

- **OQ1**: coleção STAC e provedor com DN de nível 1 da banda 10 e das bandas de NDVI, com coeficientes de calibração. Resolver antes de implementar US2.1 e US3.1 e antes do walking skeleton.
- **OQ2**: disponibilidade do Clay v1.5 em `geo-foundation-models`, do servidor MCP `geo-embedding-search` e de uma base global de embeddings compatível. Resolver antes de implementar US7.1.
- **OQ5 (resolvida pela pessoa, ADR-010)**: quando o Clay v1.5, o servidor MCP ou a base global de embeddings falham, o pipeline preserva todas as saídas geoespaciais geradas, indica de forma clara que a análise de similaridade está incompleta, termina com um código de saída documentado e diferente de zero para execução parcial e nunca fabrica embeddings nem resultados de similaridade. Os valores exatos dos códigos de saída são definidos em Functional Design. A disponibilidade do acesso ao Landsat (OQ1), do Clay v1.5 e de uma base global de embeddings (OQ2) continua sendo pré-requisito técnico de validação, priorizado nas etapas de construção correspondentes.

---

## US1.1 — Definir a área de interesse

**Como** Ana (analista urbana), **quero** informar a área de interesse ou usar a de Denver por padrão, **para que** eu analise a cidade que me interessa sem alterar código.

- **Prioridade**: Must Have
- **Requisitos**: FR1.1, FR1.2, FR1.3, FR1.4
- **Dependências**: nenhuma
- **INVEST**: independente (primeiro passo); pequena (validação e leitura de uma geometria); testável pelos critérios abaixo.

**Critérios de aceitação**

- **AC1.1.1** Given nenhuma área informada, When eu executo o pipeline, Then ele usa a região metropolitana de Denver com o bounding box `[-105.1, 39.6, -104.7, 39.9]` (oeste, sul, leste, norte, WGS84).
- **AC1.1.2** Given um bounding box ou uma geometria GeoJSON arbitrária, When eu a informo na CLI ou na configuração, Then o pipeline a usa como área de interesse sem alteração de código.
- **AC1.1.3** Given uma geometria inválida, vazia ou com coordenadas fora do intervalo válido, When eu executo o pipeline, Then ele termina sem processar e a mensagem diz qual campo falhou (por exemplo, a longitude oeste) e o motivo (por exemplo, fora do intervalo de -180 a 180).

## US2.1 — Obter a cena Landsat adequada

**Como** Davi (cientista de dados), **quero** que o pipeline escolha de forma determinística a cena Landsat 8/9 mais recente com poucas nuvens, **para que** a mesma área e a mesma data de referência levem sempre à mesma cena.

- **Prioridade**: Must Have
- **Requisitos**: FR2.1 a FR2.9, FR9.6
- **Dependências**: US1.1. Pré-requisito de implementação: OQ1 resolvido.
- **INVEST**: independente de US3.1 por contrato (cena e metadados); negociável nos provedores; testável com catálogos simulados em teste, nunca na execução real.

**Critérios de aceitação**

- **AC2.1.1** Given uma área de interesse e a data de referência (data de execução em UTC, ou a informada na CLI), When o pipeline busca cenas, Then ele considera a janela inicial de 16 dias terminando na data de referência e escolhe, entre as cenas Landsat 8 ou 9 com nuvens abaixo de 20% que cobrem toda a área, a de aquisição mais recente, desempatando por menor cobertura de nuvens e depois por menor identificador de cena.
- **AC2.1.2** Given que não há cena elegível na janela inicial, When o pipeline repete a busca, Then ele usa a janela de fallback de 30 dias terminando na mesma data de referência, com o mesmo limite de nuvens.
- **AC2.1.3** Given que nenhuma cena elegível existe nas duas janelas, ou que nenhuma cena cobre a área inteira, When o pipeline termina, Then o erro informa a área, as datas pesquisadas e o limite de nuvens, e distingue essa situação de uma falha de rede, sem usar cena acima do limite nem dados simulados.
- **AC2.1.4** Given a cena escolhida, When o pipeline recupera os dados, Then ele traz a banda térmica 10, as bandas para NDVI e os metadados com os coeficientes de calibração, preferindo o servidor MCP `geo-stac`.
- **AC2.1.5** Given a coleção, a banda 10, as bandas de NDVI ou os coeficientes ausentes, When o pipeline valida a disponibilidade antes de processar, Then ele falha com mensagem que nomeia o item ausente.
- **AC2.1.6** Given qualquer execução que chegou à busca de cenas, When o pipeline grava o relatório ou o resumo de execução, Then ele registra a data de referência, a janela inicial de 16 dias, a janela de fallback de 30 dias e qual das duas forneceu a cena (ou que nenhuma forneceu).

## US3.1 — Calcular a Temperatura da Superfície Terrestre e fechar o primeiro corte

**Como** Davi (cientista de dados), **quero** a LST em graus Celsius calculada com o mono-window e uma visualização e um resumo da execução sobre uma área pequena, **para que** eu confirme que o pipeline funciona de ponta a ponta com dados reais antes de construir o restante.

- **Prioridade**: Must Have
- **Requisitos**: FR3.1 a FR3.8, NFR6
- **Dependências**: US2.1
- **INVEST**: depende só da cena; testável com fixtures determinísticas de DN e coeficientes; o corte é verificado por arquivos e campos.

**Critérios de aceitação**

- **AC3.1.1** Given a banda 10 em DN e os coeficientes da cena, When o pipeline calcula a LST, Then ele converte para radiância e temperatura de brilho, calcula o NDVI, estima a emissividade a partir do NDVI, aplica a correção mono-window e entrega a LST em graus Celsius com pelo menos uma casa decimal e a unidade declarada.
- **AC3.1.2** Given pixels de preenchimento, nuvem, sombra de nuvem, cirro ou sem dado segundo a banda de qualidade da cena (QA_PIXEL na Collection 2), When o pipeline calcula a LST, Then esses pixels ficam mascarados e fora dos resultados.
- **AC3.1.3** Given o raster de origem, When o pipeline calcula a LST, Then a resolução, o sistema de coordenadas e os metadados são preservados e a procedência (cena, data, provedor, coeficientes) é registrada.
- **AC3.1.4** Given um produto que já é LST processada, When o pipeline o recebe, Then ele não aplica a calibração de DN.
- **AC3.1.5** Given uma área pequena (até 0,05 grau por 0,05 grau) e uma cena Landsat real recuperada por US2.1, When eu executo o primeiro corte sem clustering, H3 nem embeddings, Then ele grava (a) um PNG com a visualização da temperatura da LST em graus Celsius, com legenda e unidade, e (b) um arquivo de resumo da execução com o identificador e a data de aquisição da cena, a data de referência, as janelas de busca, a cobertura de nuvens, o número de pixels válidos, a LST mínima, média e máxima em graus Celsius e a duração de cada etapa; o corte falha se qualquer um dos dois arquivos ou campos faltar. Quando o corte não encontra nenhum pixel válido, o resumo de execução é gravado com as estatísticas de LST indicadas como indisponíveis, sem inventar valores de temperatura, o PNG não é gerado e o programa termina com código de saída diferente de zero.

## US4.1 — Obter e sobrepor os dados do OpenStreetMap

**Como** Ana (analista urbana), **quero** o uso do solo e as edificações do OpenStreetMap recuperados e alinhados à área analisada, **para que** a cobertura do solo possa ser combinada com a temperatura.

- **Prioridade**: Must Have
- **Requisitos**: FR4.1, FR4.2, FR4.3, FR4.4, FR4.6
- **Dependências**: US1.1. A classificação por célula H3 pertence a US5.1; US4.1 não depende de US5.1.
- **INVEST**: independente da LST; testável com polígonos fixos e uma resposta gravada da Overpass.

**Critérios de aceitação**

- **AC4.1.1** Given a área de interesse, When o pipeline recupera dados do OpenStreetMap, Then ele traz polígonos de uso do solo e pegadas de edificações pela Overpass API, preferindo o servidor MCP `geo-vector`, e registra a consulta e a data da extração.
- **AC4.1.2** Given os polígonos e as pegadas recuperados, When o pipeline os prepara para a sobreposição, Then eles ficam recortados pela área de interesse e no mesmo sistema de coordenadas dos dados térmicos, prontos para a sobreposição de US5.1.
- **AC4.1.3** Given que a Overpass API está indisponível ou devolve erro, When o pipeline roda, Then a etapa falha com mensagem que a nomeia, sem dados simulados.

## US5.1 — Agregar em H3, classificar a cobertura e detectar ilhas de calor

**Como** Ana (analista urbana), **quero** que o pipeline agregue a LST em células H3 de resolução 9, classifique a cobertura do solo de cada célula e agrupe as células quentes em ilhas de calor ordenadas, **para que** eu saiba onde estão as maiores ilhas de calor e o que as cobre.

- **Prioridade**: Must Have
- **Requisitos**: FR5.1 a FR5.9, FR4.4, FR4.5, FR4.7, FR4.8, FR9.1, FR9.2, FR9.5
- **Dependências**: US3.1 e US4.1. A classificação de cobertura por célula fica nesta história para que a dependência vá em uma só direção.
- **INVEST**: testável com grades H3 e valores fixos; as regras do limiar, da cobertura e do ranking são explícitas. Tem oito critérios por reunir a agregação, a classificação e a detecção, que dependem das mesmas células.

**Critérios de aceitação**

- **AC5.1.1** Given a LST válida, When o pipeline agrega em células H3 de resolução 9, Then calcula a média e o desvio padrão dos valores agregados, marca como quentes as células com LST maior que a média mais 2 desvios padrão, exclui as células sem pixel válido e informa quantas foram excluídas.
- **AC5.1.2** Given as células H3 e os dados de US4.1, When o pipeline classifica a cobertura de cada célula, Then a cobertura dominante é a classe com maior área na célula, em empate de área vale a de menor rótulo em ordem alfabética, e a área sem nenhum polígono OSM conta como a classe `unclassified`, que disputa a dominância como qualquer outra.
- **AC5.1.3** Given uma edificação sobreposta a um polígono de uso do solo, When o pipeline calcula as áreas da célula, Then a área sobreposta conta uma só vez, como classe `building`.
- **AC5.1.4** Given células quentes, When o pipeline as agrupa, Then cada ilha de calor é um grupo conexo de células a distância 1 na grade H3 (compartilham uma aresta) e traz identificador, posição, número de células, área em km², LST média e máxima, cobertura dominante e centroide, e o pipeline não usa outro algoritmo de clustering.
- **AC5.1.5** Given várias ilhas de calor, When o pipeline as ordena, Then a ordem é por área decrescente, depois por LST média decrescente, depois pelo menor identificador `HI-<índice H3>`, onde o índice é o menor índice H3 lexicográfico entre as células do grupo.
- **AC5.1.6** Given a mesma cena e os mesmos parâmetros, When o pipeline roda duas vezes, Then os grupos, o ranking, os identificadores e a cobertura dominante de cada célula são idênticos.
- **AC5.1.7** Given que nenhuma célula ultrapassa o limiar, When o pipeline termina, Then a detecção resulta em zero ilhas de calor, sem falha, e o mapa de calor H3 continua preservado.
- **AC5.1.8** Given menos de 30 células H3 válidas ou desvio padrão zero, When o pipeline chega à detecção, Then ele não aplica o limiar, preserva o mapa de calor H3 e o relatório informa que o limiar não é confiável e o motivo, omite as sugestões de mitigação e a busca de similaridade com a indicação de que não se aplicam, e esse resultado é distinto de "nenhuma ilha de calor detectada". O mínimo de 30 células é uma suposição provisória aceita pela pessoa.

## US6.1 — Gerar o mapa de calor H3 e a visualização

**Como** Ana (analista urbana), **quero** o mapa de calor H3 em GeoJSON e uma imagem estática, **para que** eu veja a distribuição da temperatura e use o resultado em outros programas.

- **Prioridade**: Must Have
- **Requisitos**: FR6.1, FR6.2, FR8.3
- **Dependências**: US5.1
- **INVEST**: testável pelo conteúdo do GeoJSON e pela existência do PNG.

**Critérios de aceitação**

- **AC6.1.1** Given as células H3 agregadas e classificadas, When o pipeline exporta o mapa de calor, Then o GeoJSON traz, para cada célula, o valor de temperatura e a cobertura do solo dominante.
- **AC6.1.2** Given o mapa de calor H3, When o pipeline gera a visualização, Then ele grava um PNG estático do mapa de calor.
- **AC6.1.3** Given que nenhuma ilha de calor foi detectada, When o pipeline termina, Then o GeoJSON do mapa de calor e o PNG ainda são gerados com as temperaturas válidas.

## US7.1 — Encontrar padrões urbanos semelhantes com Clay v1.5

**Como** Ana (analista urbana), **quero** comparar as maiores ilhas de calor com padrões urbanos semelhantes no mundo, **para que** eu aprenda com cidades parecidas.

- **Prioridade**: Must Have
- **Requisitos**: FR7.1 a FR7.10, FR9.6
- **Dependências**: US5.1. Pré-requisito técnico de validação, ainda em aberto: OQ2 (Clay v1.5 em `geo-foundation-models`, servidor MCP `geo-embedding-search` e base global de embeddings compatível), validado antes de implementar esta história. O comportamento quando alguma dessas dependências falha foi decidido (OQ5, ADR-010).
- **INVEST**: negociável no mecanismo de busca, sem trocar o modelo; testável com respostas de busca gravadas em teste, nunca na execução real.

**Critérios de aceitação**

- **AC7.1.1** Given as ilhas de calor ranqueadas, When o pipeline gera embeddings, Then ele usa o Clay v1.5, preferindo o servidor MCP `geo-foundation-models`, para as 5 maiores ilhas e, havendo menos de 5, apenas para as existentes, informando o número.
- **AC7.1.2** Given um embedding de ilha, When o pipeline busca na base global de embeddings, preferindo o servidor MCP `geo-embedding-search`, Then devolve as 3 melhores correspondências com localização geográfica, pontuação de similaridade e metadados e, se a base devolver menos de 3, o relatório lista as disponíveis e informa quantas vieram.
- **AC7.1.3** Given a base de embeddings usada, When o pipeline calcula a similaridade, Then usa a métrica definida pela base, a registra no relatório junto com a versão do modelo, os metadados dos embeddings, a base (nome e versão ou data) e a procedência.
- **AC7.1.4** Given o modelo e a base, When o pipeline valida a compatibilidade antes de usá-los, Then confere a versão Clay v1.5, a dimensão do vetor, o sensor e a resolução de entrada e o período dos dados, e registra o resultado; uma consulta de embeddings por localização só vale como busca global depois de verificado e registrado que a base é global e que a consulta compara o vetor da ilha com os vetores da base.
- **AC7.1.5** Given que o Clay v1.5, o servidor MCP `geo-embedding-search` ou a base global de embeddings não estão disponíveis (OQ2), When o pipeline roda, Then todas as saídas geoespaciais já geradas são preservadas, o relatório documenta a limitação e indica de forma clara que a análise de similaridade está incompleta, o programa termina com o código de saída documentado e diferente de zero para execução parcial, e não há troca por outro modelo, dados simulados nem embeddings ou resultados de similaridade fabricados (OQ5, ADR-010).

## US8.1 — Gerar as saídas e o relatório com sugestões de mitigação

**Como** Ana (analista urbana), **quero** executar uma CLI local que entregue os polígonos das ilhas de calor e um relatório-resumo com sugestões de mitigação, **para que** eu leve o resultado direto para o meu estudo.

- **Prioridade**: Must Have
- **Requisitos**: FR8.1 a FR8.7, FR9.1
- **Dependências**: US5.1, US6.1, US7.1
- **INVEST**: testável pela presença e pelo conteúdo dos arquivos e pelo código de saída.

**Critérios de aceitação**

- **AC8.1.1** Given uma execução local pela CLI Python, When o pipeline termina com sucesso, Then ele grava o GeoJSON das ilhas de calor com seus metadados, o GeoJSON do mapa de calor H3, o PNG e o relatório-resumo, sem implantação em nuvem e sem API REST.
- **AC8.1.2** Given ilhas de calor detectadas, When o pipeline gera o relatório, Then ele traz as ilhas detectadas, as estatísticas de temperatura, as localizações geográficas, a cobertura do solo, os padrões urbanos semelhantes, as sugestões de mitigação do calor urbano e a data de referência e as janelas de busca da cena (AC2.1.6).
- **AC8.1.3** Given cada ilha de calor detectada, When o relatório traz as sugestões, Then há ao menos uma por ilha, baseada na cobertura dominante e nas demais classes, citando a ilha, a classe e a participação em área que a motivou, sem afirmar nem estimar redução de temperatura, e dizendo que não há base quando a cobertura do solo não está disponível.
- **AC8.1.4** Given que nenhuma ilha de calor foi detectada, ou que o limiar não é confiável (AC5.1.8), When o pipeline gera os arquivos, Then a coleção de polígonos é um `FeatureCollection` GeoJSON válido sem feições, o mapa de calor H3 e o PNG são mantidos, e o relatório declara o motivo e indica que sugestões e busca de similaridade não se aplicam.
- **AC8.1.5** Given que alguma etapa falha, When o pipeline termina, Then o código de saída é diferente de zero e a mensagem nomeia a etapa.

## US9.1 — Executar localmente de forma reproduzível e rastreável

Esta é uma história transversal de propósito. Ela reúne requisitos que valem para todo o pipeline e cujos critérios são verificados a cada etapa e, no fim, no conjunto. Não é um módulo a construir isoladamente.

**Como** Davi (cientista de dados), **quero** uma execução local reproduzível, com procedência, tempos registrados, tentativas e timeouts configuráveis e segredos fora do repositório, **para que** eu confie nos resultados e os repita.

- **Prioridade**: Must Have
- **Requisitos**: FR9.3, FR9.4, FR9.6, NFR1, NFR2, NFR3, NFR4, NFR5, NFR7, NFR8
- **Dependências**: vale para US1.1 a US8.1. O comportamento de OQ5 já está decidido (ADR-010); os valores dos códigos de saída são definidos em Functional Design.
- **INVEST**: testável por execuções repetidas, logs e verificações de CI.

**Critérios de aceitação**

- **AC9.1.1** Given a mesma cena e os mesmos parâmetros, When as etapas locais rodam duas vezes, Then os resultados de LST, agregação, classificação, detecção e ranking são idênticos, e o relatório registra a cena, os parâmetros, a data da consulta OSM e a versão do Clay, além da procedência de cada saída.
- **AC9.1.2** Given uma execução completa, When ela termina, Then o log e o relatório trazem a duração de cada etapa e a duração total e as contagens (pixels válidos, células, ilhas), sem limite de tempo obrigatório.
- **AC9.1.3** Given credenciais de API, When o pipeline as lê, Then elas vêm de variáveis de ambiente de um arquivo `.env` fora do git, e um `.env.example` documenta todas as variáveis.
- **AC9.1.4** Given a escrita de saídas e as chamadas de rede (STAC, Overpass, MCP), When o pipeline roda, Then os arquivos são gravados de forma atômica, sem arquivo parcial, e a política de timeout e de tentativas é configurável e documentada, com estes parâmetros: tempo limite por chamada, número máximo de tentativas, espera inicial, fator de crescimento da espera e espera máxima; uma chamada que excede o tempo limite configurado é interrompida, as tentativas não passam do máximo, a espera cresce entre elas sem passar da espera máxima, e nenhuma tentativa repete um efeito colateral. Os valores padrão são definidos na geração de código, documentados na configuração e os efetivos aparecem no relatório.
- **AC9.1.5** Given o repositório e o CI, When eu verifico a qualidade, Then a cobertura de linhas em `src/` é de pelo menos 80% e o CI falha quando ela fica abaixo de 80%, Black e Ruff passam em pre-commit e em CI, e rasters e extrações brutas não entram no git.
- **AC9.1.6** Given o Clay v1.5, o servidor MCP ou a base global de embeddings indisponíveis (OQ2) ou qualquer outra dependência externa indisponível, When o pipeline detecta isso, Then ele documenta a indisponibilidade no relatório, sem substituir dados reais por simulados nem introduzir modelos de fundação alternativos; quando a dependência é de embeddings (OQ2), as saídas geoespaciais já geradas são preservadas, a similaridade é indicada como incompleta e o programa termina com o código de saída documentado para execução parcial; para qualquer outra dependência externa indisponível, a etapa falha com mensagem que a nomeia e o código de saída é o de falha (OQ5, ADR-010).

---

## Rastreabilidade com os requisitos do curso

| Requisito do curso | Requisitos funcionais | Histórias |
|---|---|---|
| REQ-1 | FR1 | US1.1 |
| REQ-2 | FR2 | US2.1 |
| REQ-3 | FR3 | US3.1 |
| REQ-4 | FR4 | US4.1, US5.1 |
| REQ-5 | FR5, FR6 | US5.1, US6.1 |
| REQ-6 | FR7 | US7.1 |
| REQ-7 | FR6, FR8 | US6.1, US8.1 |
| (transversal) | FR9, NFR1 a NFR8 | US9.1 e critérios das demais histórias |

Os sete requisitos do curso continuam obrigatórios. OQ1 e OQ2 são validações técnicas a resolver, nas etapas de construção correspondentes, antes de implementar as histórias que dependem delas, e não retiram funcionalidade. OQ5 está decidido (ADR-010).

## Prioridades

Todas as nove histórias são Must Have [Q4]. O limite do MVP só é decidido em Delivery Planning.
