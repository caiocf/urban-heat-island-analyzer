## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-11T06:12:54Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/construction/u1-skeleton-lst/nfr-design/reliability-design.md > `call_with_policy` e mapeamento de erros para categorias de `ToolError` | O mapeamento usa códigos HTTP (429, 5xx para `upstream`; 401 e 403 para `authentication`; 400 e 404 para `validation`). Em leituras por `rasterio` esses códigos não existem como atributo: o erro chega como `RasterioIOError` com texto livre, e uma resposta 403 costuma aparecer como "not recognized as a supported file format". Com `GDAL_HTTP_MAX_RETRY=0`, o GDAL também não repete 503. Além disso, o GDAL guarda em cache de processo o resultado de acesso a URLs, então uma nova tentativa no mesmo processo pode devolver a falha antiga em vez de refazer a requisição (a confirmar na sonda). Sem uma regra para isso, NFR5.5 (não repetir autenticação, repetir falha transitória) não é satisfeito para a leitura real de pixels, que é o caminho do walking skeleton. | Acrescentar ao design uma regra de classificação para `adapters/raster_gdal`: extrair o código HTTP da mensagem do GDAL ("HTTP response code: NNN") ou validar o acesso ao ativo antes com `httpx` (a própria sonda de BR3.12), com categoria padrão `network` quando não houver código. Declarar que o cache HTTP do GDAL é limpo ou desativado entre tentativas. Cobrir os dois pontos nos testes de leitura simulada de NFR5.3. | New |
| R-02 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/construction/u1-skeleton-lst/nfr-design/security-design.md > Leitura autenticada por rasterio e GDAL | O desenho cobre só autenticação por opções de sessão dentro de `rasterio.Env` (cabeçalho, cookie ou token). As opções de nomes `GDAL_HTTP_TIMEOUT`, `GDAL_HTTP_CONNECTTIMEOUT` e `GDAL_HTTP_MAX_RETRY` são válidas e o escopo por bloco é plausível. Mas a OQ1 pode terminar em URL assinada (por exemplo SAS ou S3 pré-assinada), em que a credencial está na própria URL, o que contradiz "nunca se grava credencial na URL" (NFR3.8c). Se terminar em cookie do GDAL, `GDAL_HTTP_COOKIEJAR` grava a sessão em disco. Nenhum dos dois casos tem regra. | Registrar que, se a sonda indicar URL assinada, ela fica só em memória como `SensitiveUrl` e nunca vai a log ou resumo. Se indicar arquivo de cookie, ele fica em `work/<run_id>/` (ignorado pelo git) e é removido ao fim da execução. Isso não bloqueia o esqueleto e pode ser fechado quando a sonda responder. | New |
| R-03 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/construction/u1-skeleton-lst/nfr-design/traceability.json > `upstream_ids` | A lista tem 22 IDs e deixa de fora IDs que os requisitos aprovados definem e que os documentos de design tratam em prosa: NFR7.1 a NFR7.4, NFR2.3, NFR3.7 e NFR4.1 a NFR4.5. A verificação automática de cobertura a montante pode apontar esses IDs como sem cobertura. Os comandos de sensor estavam bloqueados para este revisor e não foram executados, então isso foi checado só à mão. | Incluir esses IDs em `upstream_ids` e `coverage`, apontando para `observability-design.md`, `tech-stack-decisions.md` e o design de segurança, ou marcá-los `N/A` com o motivo. | New |
| R-04 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/construction/u1-skeleton-lst/nfr-design/performance-design.md > linha PNG e Precisão | A rastreabilidade diz "unidade em todas as saídas" para NFR6.1, mas o design só descreve a legenda em °C do PNG. Não diz onde a unidade e as casas decimais ficam no raster gravado (tag do GeoTIFF) nem no resumo (duas casas). | Acrescentar uma linha: tag de unidade no GeoTIFF, `degC` no resumo, formatação com 2 casas no resumo e pelo menos 1 casa no PNG. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| sensor-traceability | Bloqueado por regra de permissão para este revisor | Verificação manual: o JSON é válido, todos os alvos de `coverage` são não vazios e apontam para desenhos existentes. Faltam IDs a montante (ver Minor acima). |
| sensor-required-sections | Bloqueado por regra de permissão para este revisor | Verificação manual: `security-design.md` tem Sources, defesa em camadas, redação, leitura por rasterio, validação e ameaças. Nenhum modelo de seções foi fornecido para comparar. |
| sensor-upstream-coverage | Bloqueado por regra de permissão para este revisor | Verificação manual: os requisitos de segurança NFR3.1 a NFR3.6 e NFR3.8 têm design. NFR3.7 não aparece no `traceability.json`. |

### Summary

O design satisfaz as metas mensuráveis de NFR1 a NFR8 e não contradiz as regras funcionais, os ADRs 002, 003, 005, 008 e 009 nem as restrições aprovadas: sem limite fixo de pixels ou GeoJSON, 1,5 GB só como objetivo medido, TLS, timeout, tentativas e redação estendidos ao GDAL, tratamento do PNG antigo e proteção do git em três camadas. O uso de `rasterio.Env` com `GDAL_HTTP_*` é tecnicamente plausível e não bloqueia o esqueleto com dados reais, com a OQ1 ainda aberta. Não há abstração desnecessária: circuit breaker, bulkhead e jitter foram descartados com motivo. O ponto a decidir antes de implementar é a classificação de erros e a nova tentativa em leituras do GDAL, que o mapeamento por código HTTP do design não atende.
