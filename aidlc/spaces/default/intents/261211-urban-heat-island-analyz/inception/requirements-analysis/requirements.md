# Requisitos — Urban Heat Island Analyzer

## Sources

- [desc] Initial description: pedido original da pessoa (analisador de Ilhas de Calor Urbano com Landsat, LST, OpenStreetMap, clustering espacial, mapa de calor H3 e embeddings).
- [scope] Workflow-selected scope: classic (Standard depth).
- [Q1]–[Q8]: respostas em `requirements-analysis-questions.md`, incluindo as linhas finais do Q8 (sugestões de mitigação; execução local, sem implantação em nuvem nem API REST).
- [course] Instruções da pessoa sobre os requisitos do curso GeoAI do AWS Skill Builder (REQ-1 a REQ-7), dadas por escrito no portão de aprovação deste estágio.
- [memory:M1] Práticas da equipe em `team-practices.md` (practices-discovery): test-after, 80% de cobertura em `src/`, Black + Ruff, segredos em `.env`, walking skeleton primeiro.

## Análise da intenção

A pessoa quer uma ferramenta de linha de comando, executada localmente, que para uma área de interesse encontre ilhas de calor urbano a partir de dados térmicos de satélite e as compare com padrões urbanos semelhantes no mundo. As saídas são polígonos de ilhas de calor, um mapa de calor indexado por H3, uma visualização estática e um relatório com sugestões de mitigação. O método segue o curso GeoAI do AWS Skill Builder [course].

Público: analista urbano e cientista de dados que executam o pipeline localmente. Não há autenticação nem múltiplos usuários (ferramenta local de usuário único).

O escopo permanece o do curso. Nenhuma tecnologia foi acrescentada. Três requisitos de robustez vêm da lista de casos de borda e não do curso: a opção de informar a data de referência na CLI (FR2.8), a escrita atômica de arquivos (FR9.3) e os timeouts com espera crescente (FR9.4). Estão marcados como `[corner-checklist]` e a pessoa pode removê-los.

## Requisitos funcionais

### FR1 — Área de interesse [Q1]
- **FR1.1** O sistema deve aceitar uma área de interesse como bounding box ou geometria GeoJSON arbitrária.
- **FR1.2** O sistema deve usar por padrão a região metropolitana de Denver, Colorado, EUA, com bounding box `[-105.1, 39.6, -104.7, 39.9]` (oeste, sul, leste, norte, em graus WGS84).
- **FR1.3** O sistema deve permitir configurar outra área de interesse sem alterar código.
- **FR1.4** O sistema deve rejeitar uma geometria inválida, vazia ou fora do intervalo de coordenadas válido, com mensagem que diga qual campo falhou (por exemplo, longitude oeste) e o motivo (por exemplo, fora do intervalo de -180 a 180).

### FR2 — Recuperação de dados Landsat [Q2]
- **FR2.1** O sistema deve recuperar a banda térmica 10 do Landsat 8/9 por catálogos STAC.
- **FR2.2** O sistema deve preferir o servidor MCP `geo-stac` para descoberta de dados.
- **FR2.3** O sistema deve escolher a cena de forma determinística entre as candidatas elegíveis, na ordem: (1) maior data e hora de aquisição; (2) em empate, menor cobertura de nuvens; (3) em empate, menor identificador de cena em ordem lexicográfica. Uma candidata elegível é uma cena Landsat 8 ou 9 com cobertura de nuvens estritamente menor que 20% e que cobre toda a área de interesse (ver FR2.9).
- **FR2.4** Quando não houver cena elegível na janela inicial (ver FR2.8), o sistema deve repetir a busca em uma janela de fallback de 30 dias, aplicando o mesmo limite de nuvens (menor que 20%) e os mesmos critérios de FR2.3, e informar no relatório qual janela forneceu a cena.
- **FR2.5** O sistema deve recuperar as bandas espectrais e os metadados necessários para NDVI e LST, incluindo os coeficientes de calibração.
- **FR2.6** O sistema deve validar a disponibilidade dos dados (coleção, banda térmica, bandas para NDVI, coeficientes) antes de processar, e falhar com mensagem que nomeia o item ausente.
- **FR2.7** Quando nenhuma cena elegível existir nas duas janelas, o sistema deve terminar com erro que informa a área, as datas pesquisadas e o limite de nuvens, distinto de uma falha de rede. O sistema não deve usar uma cena acima do limite de nuvens nem dados simulados.
- **FR2.8** O sistema deve definir a data de referência como a data de execução em UTC, com opção de informá-la na CLI. A janela inicial é de 16 dias terminando na data de referência (inclusive), e a janela de fallback é de 30 dias terminando na mesma data de referência (inclusive). A data de referência e as duas janelas devem constar no relatório. A janela inicial de 16 dias e a janela de fallback de 30 dias foram aceitas pela pessoa. A opção de informar a data de referência na CLI é `[corner-checklist]`.
- **FR2.9** O sistema deve exigir que uma única cena cubra toda a área de interesse. Se nenhuma cena cobrir a área inteira, a cena não é elegível e vale FR2.7. Mosaico de cenas está fora de escopo.

### FR3 — Cálculo da Temperatura da Superfície Terrestre [Q3]
- **FR3.1** O sistema deve converter os números digitais (DN) da banda 10 em radiância e em temperatura de brilho, com os coeficientes de calibração da cena.
- **FR3.2** O sistema deve calcular o NDVI a partir das bandas espectrais necessárias.
- **FR3.3** O sistema deve estimar a emissividade a partir do NDVI e aplicar a correção correspondente (algoritmo mono-window).
- **FR3.4** O sistema deve calcular a LST e expressá-la em graus Celsius.
- **FR3.5** O sistema deve mascarar pixels de preenchimento (fill), nuvem, sombra de nuvem, cirro e sem dado, usando a banda de qualidade da cena (QA_PIXEL na Collection 2). Se o provedor escolhido usar outra banda de qualidade, o relatório deve nomeá-la.
- **FR3.6** O sistema deve preservar a resolução, o sistema de coordenadas e os metadados do raster de origem durante o processamento.
- **FR3.7** O sistema deve registrar a procedência dos dados (cena, data, provedor, coeficientes usados).
- **FR3.8** O sistema não deve aplicar a calibração de DN a produtos que já são LST processada.

### FR4 — Uso do solo do OpenStreetMap [Q4]
- **FR4.1** O sistema deve recuperar polígonos de uso do solo do OpenStreetMap para a área de interesse, por meio da Overpass API.
- **FR4.2** O sistema deve recuperar as pegadas de edificações da área de interesse.
- **FR4.3** O sistema deve preferir o servidor MCP `geo-vector` quando aplicável.
- **FR4.4** O sistema deve sobrepor o uso do solo à análise térmica.
- **FR4.5** O sistema deve classificar cada célula H3 pelo tipo dominante de cobertura do solo, que é a classe com maior área dentro da célula. Em empate de área, vale a classe de menor rótulo em ordem alfabética.
- **FR4.6** O sistema deve registrar a procedência dos dados OSM (consulta, data da extração).
- **FR4.7** A área da célula não coberta por nenhum polígono OSM deve contar como a classe `unclassified`, que disputa a dominância como qualquer outra classe.
- **FR4.8** Onde uma pegada de edificação se sobrepõe a um polígono de uso do solo, a área deve contar uma só vez, como classe `building`.

### FR5 — Agregação em H3 e detecção de ilhas de calor [Q5, Q6, course]
- **FR5.1** O sistema deve agregar os valores de LST válidos em células H3 de resolução 9.
- **FR5.2** O sistema deve calcular a média e o desvio padrão dos valores de LST válidos agregados.
- **FR5.3** O sistema deve marcar como quentes as células com LST maior que a média mais 2 desvios padrão.
- **FR5.4** O sistema deve definir uma ilha de calor como um grupo conexo de células H3 quentes de resolução 9, onde duas células são adjacentes quando estão a distância 1 na grade H3 (compartilham uma aresta).
- **FR5.5** O sistema deve ordenar as ilhas de calor por área geográfica decrescente, calculada em km² como a soma das áreas das células H3 do grupo, arredondada a 6 casas decimais. Em empate de área, vale a maior LST média (intensidade térmica), e em novo empate o menor identificador estável (FR5.8).
- **FR5.6** O sistema deve gerar metadados por ilha de calor (identificador, posição no ranking, número de células, área em km², LST média e máxima em graus Celsius, cobertura do solo dominante, centroide).
- **FR5.7** O sistema não deve usar outro algoritmo de clustering sem necessidade técnica e aprovação da pessoa.
- **FR5.8** O identificador estável de uma ilha de calor deve ser derivado do menor índice H3 (em ordem lexicográfica) entre suas células, no formato `HI-<índice H3>`.
- **FR5.9** O resultado da detecção (grupos, ranking e identificadores) deve ser idêntico para a mesma cena e os mesmos parâmetros.

### FR6 — Mapa de calor H3 [Q6, Q8]
- **FR6.1** O sistema deve exportar o mapa de calor indexado por H3 como GeoJSON, com o valor de temperatura e a cobertura do solo dominante de cada célula.
- **FR6.2** O sistema deve gerar uma visualização estática do mapa de calor em PNG.

### FR7 — Embeddings e padrões urbanos semelhantes [Q7, course]
- **FR7.1** O sistema deve gerar embeddings com o modelo de fundação geoespacial Clay v1.5 para as 5 maiores ilhas de calor detectadas, segundo o ranking de FR5.5.
- **FR7.2** O sistema deve preferir o servidor MCP `geo-foundation-models` para as operações de embedding.
- **FR7.3** O sistema deve buscar, em uma base global de embeddings compatível, padrões urbanos semelhantes, preferindo o servidor MCP `geo-embedding-search`. A busca depende da confirmação das questões abertas OQ1 e OQ2.
- **FR7.4** O sistema deve devolver as 3 melhores correspondências de cada ilha de calor, com localização geográfica, pontuação de similaridade e metadados. Quando a base devolver menos de 3 correspondências para uma ilha, o relatório deve listar as disponíveis e informar quantas foram devolvidas.
- **FR7.5** O sistema deve registrar a versão do modelo, os metadados dos embeddings, a base consultada (nome e versão ou data) e a procedência dos dados.
- **FR7.6** O sistema deve validar a compatibilidade e a disponibilidade do modelo e da base global antes de usá-los. A validação deve verificar: versão Clay v1.5, dimensão do vetor, sensor e resolução de entrada, e período dos dados, e registrar o resultado.
- **FR7.7** O sistema não deve trocar o Clay v1.5 por outro modelo de embeddings. Quando o modelo, os dados ou o servidor MCP não estiverem disponíveis, o sistema deve documentar a limitação no relatório e pedir aprovação da pessoa antes de qualquer alternativa.
- **FR7.8** Quando houver menos de 5 ilhas de calor detectadas, o sistema deve gerar embeddings apenas para as existentes e informar o número.
- **FR7.9** A métrica de similaridade deve ser a definida pela base de embeddings compatível (por exemplo, a métrica do índice vetorial da base). O sistema deve registrá-la no relatório e não deve fixar uma métrica própria que a base não use.
- **FR7.10** Uma consulta de embeddings por localização (como `lookup_embeddings`) não deve ser tratada como busca de similaridade global. Só vale como busca de similaridade global depois de verificado, e registrado no relatório, que a base é global e que a consulta compara o vetor da ilha com os vetores da base.

### FR8 — Interface e saídas [Q8, course]
- **FR8.1** O sistema deve oferecer uma CLI Python como interface inicial, executada localmente.
- **FR8.2** O sistema deve gerar um GeoJSON com os polígonos das ilhas de calor e seus metadados.
- **FR8.3** O sistema deve gerar o mapa de calor H3 em GeoJSON (ver FR6.1) e a visualização estática em PNG (ver FR6.2).
- **FR8.4** O sistema deve gerar um relatório-resumo com as ilhas de calor detectadas, estatísticas de temperatura, localizações geográficas, informações de cobertura do solo, padrões urbanos semelhantes e sugestões de mitigação do calor urbano. Para cada ilha de calor detectada, o relatório deve trazer ao menos uma sugestão, baseada na cobertura do solo dominante e nas demais classes de cobertura da ilha (por exemplo, a participação de `building` e de vegetação). Cada sugestão deve citar a ilha, a classe de cobertura e a participação em área que a motivou. O relatório não deve afirmar nem estimar redução de temperatura. Quando a cobertura do solo não estiver disponível, o relatório deve dizer isso e não gerar sugestão específica.
- **FR8.5** O sistema deve terminar com código de saída diferente de zero e mensagem que nomeia a etapa quando alguma etapa falhar.
- **FR8.6** Quando nenhuma ilha de calor for detectada, o sistema deve gerar o relatório com a declaração de que nenhuma ilha de calor foi detectada, e o relatório não deve trazer sugestões de mitigação nem busca de similaridade, com a indicação de que não se aplicam.
- **FR8.7** O sistema deve rodar sem implantação em nuvem e sem API REST. As consultas a STAC, Overpass e MCP são acessos de dados e não contam como implantação.

### FR9 — Casos de borda [corner-checklist, course]
- **FR9.1** Quando nenhuma célula ultrapassar o limiar, o sistema deve preservar o mapa de calor H3 de temperatura (FR6.1) e a visualização (FR6.2), e gerar o relatório de FR8.6. Somente a coleção de polígonos de ilhas de calor deve ficar vazia, como um `FeatureCollection` GeoJSON válido sem feições. O resultado deve ser distinto de uma falha.
- **FR9.2** Quando a área de interesse tiver menos de 30 células H3 válidas ou desvio padrão zero, o sistema não deve aplicar o limiar estatístico, deve preservar o mapa de calor H3, e deve gerar o relatório informando que o limiar não é confiável e o motivo. O relatório deve omitir sugestões de mitigação e busca de similaridade, com a indicação de que não se aplicam. Esse resultado é distinto de "nenhuma ilha de calor detectada". O mínimo de 30 células é uma suposição provisória aceita pela pessoa para este projeto educacional.
- **FR9.3** [corner-checklist] As escritas de arquivos de saída devem ser atômicas (escrever e renomear), sem deixar arquivo parcial.
- **FR9.4** [corner-checklist] Toda chamada de rede (STAC, Overpass, MCP) deve ter timeout, e tentativas repetidas devem usar espera crescente com limite, sem repetir efeitos colaterais.
- **FR9.5** Células H3 sem pixel válido devem ficar fora do mapa e das estatísticas, com a contagem informada, e não valer zero.
- **FR9.6** [ajustado em 2026-12-11 por ADR-011, aprovado pela pessoa: a única exceção é o modo de demonstração sintética local, ativado só por `--demo-synthetic` e rotulado em toda saída; fora dele, vale o texto a seguir] O sistema não deve substituir dados reais por dados simulados nem introduzir modelos de fundação alternativos. Qualquer dependência externa indisponível deve ser documentada no relatório, e o sistema deve parar ou pedir aprovação, conforme FR2.7 e FR7.7.

## Rastreabilidade com os requisitos do curso

A numeração REQ-1 a REQ-7 vem da pessoa [course]. A pessoa confirmou que esta tabela confere com o curso GeoAI do AWS Skill Builder e pediu que REQ-7 referencie também FR6, porque o mapa de calor H3 é uma saída exigida.

| Requisito do curso | Descrição (leitura deste documento) | Requisitos funcionais |
|---|---|---|
| REQ-1 | Definir a área de interesse | FR1 |
| REQ-2 | Recuperar dados térmicos do Landsat | FR2 |
| REQ-3 | Calcular a Temperatura da Superfície Terrestre | FR3 |
| REQ-4 | Sobrepor o uso do solo do OpenStreetMap | FR4 |
| REQ-5 | Detectar ilhas de calor e gerar o mapa de calor H3 | FR5, FR6 |
| REQ-6 | Gerar embeddings e buscar padrões urbanos semelhantes | FR7 |
| REQ-7 | Gerar saídas e relatório com sugestões de mitigação | FR6, FR8 |
| (transversal) | Casos de borda e dados reais; sem REQ de origem próprio | FR9 |

Todo FR1 a FR9 aparece na tabela ao menos uma vez, e todo REQ-1 a REQ-7 tem ao menos um FR.

## Requisitos não funcionais

- **NFR1 Reprodutibilidade**: para a mesma cena e os mesmos parâmetros, as etapas locais (LST, agregação H3, classificação, detecção e ranking) devem produzir saídas idênticas. A busca de similaridade usa uma base externa que pode mudar, então o relatório registra a base, a versão e a data da consulta em vez de prometer o mesmo resultado.
- **NFR2 Procedência**: toda saída registra fonte, data e versão (cena Landsat, consulta OSM, versão do Clay).
- **NFR3 Segredos**: credenciais ficam em variáveis de ambiente de um arquivo `.env` fora do git, com um `.env.example` documentando-as [memory:M1].
- **NFR4 Qualidade de código**: cobertura de linhas de pelo menos 80% em `src/`, com falha em CI se regredir; Black e Ruff em pre-commit e em CI [memory:M1].
- **NFR5 Tempo de execução**: não há limite de tempo obrigatório. O sistema deve registrar no relatório e no log a duração de cada etapa e a duração total, para comparação futura.
- **NFR6 Exatidão numérica**: temperaturas em graus Celsius com pelo menos uma casa decimal, e unidades declaradas em todas as saídas.
- **NFR7 Observabilidade**: o pipeline registra em log cada etapa, a duração e as contagens (pixels válidos, células, clusters).
- **NFR8 Dados volumosos**: rasters e extrações brutas não entram no git [memory:M1].

## Restrições

- Linguagem: Python, com CLI como interface inicial [Q8].
- Execução local, sem implantação em nuvem e sem API REST nesta fase [Q8].
- Modelo de embeddings: Clay v1.5, sem substituto genérico [Q7].
- Resolução H3 fixa em 9 para a agregação final [Q1, Q6].
- Algoritmo de LST: mono-window baseado em NDVI [Q3].
- Limiar estatístico: LST maior que a média mais 2 desvios padrão [Q5].
- Metodologia de testes: test-after, com walking skeleton (Landsat, LST e saída básica) antes de clustering, H3 e embeddings [memory:M1].

## Dependências externas e disponibilidade

O estado abaixo vem da lista de ferramentas disponíveis nesta sessão e não de um teste de execução. Nada foi chamado. Cada item é validado por FR2.6 e FR7.6 antes de a implementação depender dele.

| Dependência | Uso | Estado conhecido | Se indisponível |
|---|---|---|---|
| Servidor MCP `geo-stac` | Descoberta de cenas (FR2.2) | Presente na lista desta sessão; funcionamento não testado | Usar um cliente STAC direto, sem trocar de dado |
| Servidor MCP `geo-vector` | Uso do solo e edificações (FR4.3) | Presente na lista desta sessão; funcionamento não testado | Usar a Overpass API (FR4.1) |
| Servidor MCP `geo-foundation-models` | Embeddings Clay v1.5 (FR7.2) | Presente na lista desta sessão; não verificado se oferece Clay v1.5 | Documentar a limitação e pedir aprovação (FR7.7) |
| Servidor MCP `geo-embedding-search` | Busca de similaridade global (FR7.3) | Não consta da lista de ferramentas desta sessão | Documentar a limitação e pedir aprovação (FR7.7) |
| Base global de embeddings compatível com Clay v1.5 | Busca de similaridade (FR7.3) | Não verificada | Documentar a limitação e pedir aprovação (FR7.7) |
| Coleção STAC com DN de nível 1 da banda 10 e das bandas de NDVI, com coeficientes | LST (FR2, FR3) | Não verificada | Falhar com mensagem (FR2.6). Não usar LST pronta nem dados simulados |
| Overpass API | Uso do solo OSM (FR4.1) | Serviço público; não verificado | Falhar na etapa com mensagem (FR8.5) |

Nenhuma indisponibilidade autoriza dados simulados nem outro modelo de fundação (FR9.6).

## Assumptions

- [assumption] A coleção STAC escolhida fornece DN de nível 1 da banda 10 e das bandas para NDVI, com coeficientes de calibração. Os produtos Collection 2 Level-2 já trazem LST pronta, e FR3.8 impede recalibrá-los.
- A janela inicial de 16 dias e a janela de fallback de 30 dias (FR2.8) foram aceitas pela pessoa.
- O mínimo de 30 células H3 válidas (FR9.2) é uma suposição provisória aceita pela pessoa para este projeto educacional.
- [assumption] Uma única cena cobre toda a área de interesse (FR2.9). Mosaico de cenas fica fora de escopo.
- [assumption] A pessoa tem acesso à internet para STAC, Overpass e MCP durante a execução.
- [assumption] Ferramenta de usuário único e local, sem autenticação, sem multiusuário e sem dados pessoais.
- [assumption] Uma cena Landsat por execução (sem série temporal).
- [assumption] Visualização estática em PNG simples, sem mapa base.

## Out of scope

- Série temporal e análise de tendência entre datas.
- API REST, notebook como interface principal, interface web e implantação em nuvem.
- Deploy automatizado e containerização nesta fase (Docker é só planejado) [memory:M1].
- Outros algoritmos de clustering e de LST (split-window, single-channel).
- Embeddings com modelos de fundação alternativos ou modelos genéricos de linguagem.
- Mosaico de várias cenas Landsat.
- Estimativa ou previsão de redução de temperatura por medidas de mitigação.

## Assumptions & Open Questions

- **OQ1** Item de validação técnica, mantido pela pessoa: qual coleção STAC e qual provedor fornecem DN de nível 1 com coeficientes? Resolver na validação de FR2.6, antes de implementar a funcionalidade que depende dele.
- **OQ2** Item de validação técnica, mantido pela pessoa, a resolver antes de implementar a busca de similaridade: o servidor MCP `geo-embedding-search` e a base global de embeddings compatível com Clay v1.5 existem no ambiente da pessoa? Se não, FR7.7 exige documentar a limitação e pedir aprovação. A ferramenta `lookup_embeddings` do servidor `geo-foundation-models` só serve como busca global se FR7.10 for verificado.
- **OQ3** Resolvida: a pessoa aceitou a janela inicial de 16 dias, a de fallback de 30 dias e o mínimo provisório de 30 células válidas.
- **OQ4** Resolvida: a pessoa confirmou a tabela de rastreabilidade com o curso e pediu que REQ-7 referencie também FR6.
- **OQ5** Resolvida pela pessoa no portão de Domain Design (ADR-010): se uma dependência de embeddings falhar, as saídas geoespaciais geradas são preservadas, o relatório indica que a similaridade está incompleta, o programa termina com um código de saída documentado e diferente de zero para execução parcial, e nunca se fabricam embeddings nem resultados de similaridade. Os valores dos códigos são definidos em Functional Design. A pergunta original era, em aberto: quando Clay v1.5, a base global ou o MCP de busca estiverem indisponíveis, a execução entrega as saídas das etapas já concluídas (polígonos, mapa H3, PNG) com o relatório indicando a limitação, e com qual código de saída? A decisão define comportamento do sistema e por isso não foi tomada aqui.
