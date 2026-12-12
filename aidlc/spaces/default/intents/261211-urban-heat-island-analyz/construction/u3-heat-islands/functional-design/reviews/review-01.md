## Review

**Verdict:** NOT-READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** não informada no briefing de despacho
**Iteration:** 1
**Verdict Dictated:** no

Verdict: NOT-READY

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/construction/u3-heat-islands/functional-design/rules.md > BR7.1 (excluded_cell_count) | BR7.1 calcula `excluded_cell_count` com `h3.polygon_to_cells` da "área em WGS84", mas a assinatura de C2 é `detect(lst, land_cover, context)` e nem `LstRaster` nem `LandCoverLayer` nem `RunContext` trazem a `AreaDefinition`. A única geometria de área está em `AreaDefinition.geometry`, que não atravessa C2. Um desenvolvedor não sabe de onde tirar o polígono. | Definir a fonte da área: derivar do raster (extensão menos pixels `outside_aoi`) ou obter `AreaDefinition` por um campo já existente em `RunContext.record`. Registrar a escolha em BR7.1 e em entities.md, sem mudar a assinatura de C2 sem emenda do contrato. | New |
| R-02 | Major | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/construction/u3-heat-islands/functional-design/rules.md > BR7.4 | BR7.4 só subtrai a área já contada como `building`. Polígonos `land_use_polygons` de classes diferentes que se sobrepõem (comum no OSM, e U2 BR6.5 não dissolve nem resolve sobreposições) fazem a soma das áreas por classe passar da área da célula. Isso quebra a invariante `cover_shares` soma 1 (entities.md) e a propriedade 4 (área por classe não passa da área da célula) declarada em functional-spec.md. A "área restante" para `unclassified` pode ficar negativa. | Definir a resolução de sobreposição entre classes não `building` (por exemplo, ordem de precedência fixa, ou união acumulada em ordem alfabética de classe, subtraindo o já contado). Ajustar `unclassified` para nunca ser negativa e normalizar `cover_shares`. | New |
| R-03 | Major | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/construction/u3-heat-islands/functional-design/rules.md > BR7.6 e entities.md > HeatIsland.cover_shares | `HeatIsland.cover_shares` existe em entities.md, mas nenhuma regra o calcula. BR7.6 só trata `dominant_cover`, "classe com maior área somada nas células", e as células só guardam participações, não áreas. Falta dizer qual área da célula (projetada, pela LandCoverLayer, ou esférica por `h3.cell_area`, usada em `area_km2`) multiplica as participações. U5 (C5) consome esse campo para as sugestões de mitigação. | Acrescentar a BR7.6 a fórmula de `cover_shares` da ilha (soma das áreas por classe dividida pela soma das áreas das células) e a área de célula usada, mantendo `dominant_cover` coerente com ela. | New |
| R-04 | Major | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/construction/u3-heat-islands/functional-design/rules.md > BR7.10 e entities.md > DetectionResult.data_origin | BR7.10 propaga "o `data_origin` da entrada", mas `LstRaster` (U1 entities.md) não tem `data_origin`; só `LandCoverLayer` (U2) o tem. Fica indefinido de onde vem a origem quando LST vem de uma fonte e a cobertura de outra, e qual valor vence se divergirem. ADR-011 exige que dado sintético nunca seja apresentado como real. | Definir a derivação: `synthetic` se qualquer entrada for sintética (ou uma origem da ProvenanceEntry de U1 para o LST), e como `real` combinado com `synthetic` é tratado (rejeitar ou rotular `synthetic`). Se `LstRaster` deve ganhar o campo, registrar a emenda a U1. | New |
| R-05 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/construction/u3-heat-islands/functional-design/functional-spec.md > Fluxo, passos 3 e 4 | O passo 3 devolve `threshold_unreliable` "com as células classificadas", mas a classificação de cobertura só ocorre no passo 4. `HeatCell.dominant_cover` e `cover_shares` são obrigatórios nos três estados (C5 preserva o mapa de calor H3 nos três casos). | Inverter a ordem: classificar as células (passo 4) antes de decidir o limiar, ou declarar que a classificação roda em todos os caminhos. | New |
| R-06 | Minor | aidlc/spaces/default/intents/261211-urban-heat-island-analyz/construction/u3-heat-islands/functional-design/rules.md > BR7.1 (leitura do raster) | BR7.1 lê o raster por `pixel_grid_ref` direto, enquanto `RunContext` já traz `RasterReaderPort`. Pode quebrar a injeção de dependência e os testes sem I/O de arquivo. | Dizer se a leitura passa por `context.raster` ou por rasterio diretamente. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| traceability.json (inspeção manual) | AC5.1.1 a AC5.1.8 todos com `OK` e alvo existente (BR7.1 a BR7.7, BR7.9, BR7.3); BR7.10 listada como `N/A` em `reverse`; BR7.8 está em AC5.1.6 | Cobertura de IDs consistente. Os achados acima são de conteúdo, não de rastreabilidade. |

### Summary

Os ACs estão cobertos e o desenho é coerente com C2 a C5 e com as invariantes de HeatCell e DetectionResult de U1 e U2, mas há quatro lacunas de implementabilidade (fonte da área, sobreposição de classes, `cover_shares` da ilha e origem de `data_origin`). Com mais de 2 Major o resultado é NOT-READY.
