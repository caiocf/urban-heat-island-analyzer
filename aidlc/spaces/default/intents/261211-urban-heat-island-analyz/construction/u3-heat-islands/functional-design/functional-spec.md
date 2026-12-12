# Especificação funcional — U3 `u3-heat-islands`

## Sources

- `unit-of-work.md` (U3), `stories.md` (US5.1: AC5.1.1 a AC5.1.8), `requirements.md` (FR4.4, FR4.5, FR4.7, FR4.8, FR5, FR9.1, FR9.2, FR9.5), `components.md` (`HeatIslandDetector`) e `contract-summary.md` (C2, C3, C4, C5).
- `decisions.md` (ADR-009 cálculo local, ADR-011) e `entities.md` e `rules.md` desta pasta.

## Escopo

U3 implementa `HeatIslandDetector.detect(lst, land_cover, context) -> DetectionResult` (C2). Cálculo local, sem rede (ADR-009); `geo-index` só para conferência em desenvolvimento, fora do caminho de execução. Não grava arquivos (U5). Não depende de credencial nem de validação externa.

## Fluxo

1. Conferir a pré-condição (BR7.10).
2. Agregar os pixels válidos em células H3 res 9 (BR7.1). A conversão do CRS do raster para WGS84 usa o módulo de CRS de U1.
3. Classificar a cobertura de cada célula (BR7.4) com índice espacial `shapely.STRtree` sobre as regiões disjuntas por classe construídas a partir dos polígonos de U2.
4. Se o limiar não é confiável, devolver `threshold_unreliable` (BR7.3) com as células já classificadas.
5. Marcar células quentes (BR7.2), agrupar (BR7.5), calcular atributos (BR7.6), ordenar (BR7.7).
6. Devolver `islands_detected` ou `no_islands_detected` (BR7.9) e registrar procedência.

## Estados

| status | Condição | islands |
|---|---|---|
| `threshold_unreliable` | menos de 30 células válidas ou desvio zero | vazia |
| `no_islands_detected` | limiar confiável, nenhuma célula quente | vazia |
| `islands_detected` | pelo menos uma célula quente | ordenadas |

## Prédio em duas camadas

Uma feição com tag `building` pode chegar tanto em `building_footprints` quanto em `land_use_polygons` (com classe `building`). A união dos dois conjuntos forma a área de edificação, contada uma só vez (BR7.4). Polígonos de classes diferentes que se sobrepõem no OSM são resolvidos pela precedência de BR7.4 (building, depois as classes em ordem alfabética), de modo que nenhuma área da célula é contada duas vezes.

## Testes

Unitários sem rede com rasters e polígonos determinísticos: agregação e exclusão, limiar e células quentes, os dois casos de limiar não confiável, nenhuma ilha, adjacência (duas ilhas separadas, ilha em anel), atributos, ranking com empates de área e de LST, cobertura dominante (unclassified, building sobreposto, empate alfabético), determinismo, pré-condição. Propriedades Hypothesis: 1 (ida e volta do índice H3: coordenada para célula para centro para célula igual, res 9) e 4 (área por classe não passa da área da célula, soma das participações igual a 1, pares célula-polígono com interseção não passam de células vezes polígonos, célula sem polígono fica unclassified). Modo sintético: qualquer entrada com `data_origin=synthetic` torna o resultado `synthetic`, inclusive com origens divergentes; polígonos OSM sobrepostos de classes diferentes mantêm a soma das participações igual a 1.

## Assumptions & Open Questions

- [assumption] Usa a biblioteca `h3` (v4) para indexação, adjacência e área, e `shapely` para áreas e interseções; ambos locais.
- [assumption] As áreas por classe são calculadas no CRS projetado da `LandCoverLayer` (o mesmo do raster, em metros).
