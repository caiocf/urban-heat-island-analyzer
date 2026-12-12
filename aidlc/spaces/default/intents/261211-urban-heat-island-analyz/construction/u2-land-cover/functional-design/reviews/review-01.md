## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-11T07:08:39Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/construction/u2-land-cover/functional-design/rules.md > BR6.3 (junção sem duplicatas) e functional-spec.md > Portas e adaptadores (FeatureBatch) | BR6.3 mantém "uma só feição por (osm_type, osm_id)" mas não diz qual geometria sobrevive. Se a fonte devolver a geometria recortada pelo bbox da parte (o que a spec deixa em aberto), um polígono ou edificação que cruza a borda de várias partes sai da junção com só um pedaço, e isso é um truncamento silencioso, o que ADR-004 e BR6.4 proíbem. Nenhum teste previsto cobre uma feição que atravessa a borda entre partes. | Definir a política de junção para feições repetidas: união das geometrias das partes, ou exigir geometria completa da fonte e verificá-la por teste. Acrescentar à lista de testes um caso com feição cruzando a borda de duas partes, conferindo que a área resultante é a da feição inteira. | New |
| R-02 | Major | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/construction/u2-land-cover/functional-design/rules.md > BR6.6 (counts.land_cover_non_polygon_dropped, land_cover_clipped_out, land_cover_invalid) e BR6.7 | Os três contadores citados em BR6.6 não têm dono nem destino. `LandCoverLayer` não os carrega (entities.md), BR6.7 só lista contagens por camada e por parte na `ProvenanceEntry` (cujo `details` é `Mapping[str, str]`), e o `counts` do contrato é de `ExecutionSummary`, montado por U5. Sem um caminho definido, U5 não consegue mostrá-los no relatório e o descarte de geometrias inválidas fica invisível para a pessoa, que é justamente o que a regra diz evitar. | Escolher e escrever o caminho: por exemplo, gravar os três contadores em `ProvenanceEntry.details` (como texto) e em `LandCoverLayer.query` ou `source_notes`, e dizer como U5 os lê. Atualizar BR6.7 e entities.md de acordo, e dar a U5 uma forma de saber os nomes das chaves. | New |
| R-03 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/construction/u2-land-cover/functional-design/rules.md > BR6.2 | A área padrão de cerca de 1.100 km2 com partes de 0,01 grau dá mais de mil partes por camada, antes de qualquer subdivisão. ADR-004 liga a troca para a Overpass direta a um teto de chamadas por camada, definido em NFR Requirements, e BR6.2 não menciona esse teto. | Registrar em BR6.2 que o teto de chamadas por camada vem de NFR Requirements e que, ao excedê-lo, a etapa falha nomeando a camada (ou segue a regra de troca de ADR-004). | New |
| R-04 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/construction/u2-land-cover/functional-design/rules.md > BR6.9 | A regra diz que o `LandCoverProvider` "confere a origem da porta" para recusar uma porta sintética na execução real, mas `VectorSourcePort` (functional-spec.md) não tem atributo ou método que informe a origem. | Acrescentar à porta um atributo de origem (por exemplo `origin: real \| synthetic`) e usá-lo na conferência. | New |
| R-05 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/construction/u2-land-cover/functional-design/rules.md > BR6.6 | A reutilização do módulo único de CRS de U1 é afirmada ("módulo único de CRS (D4)"), mas nenhuma função é nomeada. U3 também precisa converter para WGS84, e a posse das funções foi deixada para Functional Design (unit-of-work.md, nota sobre a propriedade 2). | Nomear a função de reprojeção de geometrias que U2 chama (e sua assinatura) e dizer se é uma função existente de U1 ou uma extensão dela que U2 acrescenta. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| Verificação de referências (leitura manual de traceability.json contra stories.md) | AC4.1.1, AC4.1.2 e AC4.1.3 aparecem em `upstream_ids` e em `coverage` com alvos BR6.x existentes; BR6.9 consta em `reverse` como N/A com justificativa (ADR-011) | A rastreabilidade está completa. Nenhuma ferramenta de validação foi executada, pois a definição do estágio não foi lida a fundo e nenhuma estava listada no briefing. |

### Summary

A cobertura de AC4.1.1 a AC4.1.3 é completa e o desenho é coerente com C1, C3, ADR-004 e ADR-011, incluindo a falha sem dados simulados e a completude da camada. Há duas lacunas a decidir antes de implementar, a política de junção de feições que cruzam partes e o destino dos contadores de descarte, mas nenhuma bloqueia U3, que recebe uma `LandCoverLayer` completa e já em `target_crs`.
