# Temperatura da superfície em São Paulo com dados Landsat reais

A amostra reúne **seis recortes** em Ibirapuera, Paulista e Sé. Cada área aparece em duas passagens do Landsat 8, em 16 de julho e 2 de setembro de 2025. Os GeoTIFFs contêm temperatura da superfície em graus Celsius, no sistema de coordenadas do produto de origem. A mesma escala de cores é usada nos seis mapas.

![Seis recortes de temperatura da superfície em São Paulo](comparacao.png)

As fontes são produtos oficiais USGS Landsat Collection 2 Level‑2, acessados como rasters no Microsoft Planetary Computer. Foi lida uma janela de cada raster por área. A conversão de `ST_B10` usa `DN × 0,00341802 + 149,0 − 273,15`. A máscara `QA_PIXEL` exclui preenchimento, nuvens, cirrus, sombras de nuvens e neve. Nas tabelas, a média só considera os pixels válidos. [Produto e escala do USGS](https://www.usgs.gov/landsat-missions/landsat-collection-2-surface-temperature) · [Bandas de qualidade USGS](https://www.usgs.gov/landsat-missions/landsat-collection-2-quality-assessment-bands)

- [Resumo por área e data](resumo.csv)
- [Identificadores, fontes e coordenadas dos recortes](fontes.json)
- Os seis GeoTIFFs pequenos nesta pasta são recortes derivados, com NoData igual a `-9999`.

O produto de nível 2 já traz a estimativa de temperatura da superfície processada pelo USGS. A CLI importa esses recortes com `--temperature-geotiff` e gera mapa, resumo e GeoTIFF. O cálculo a partir de cenas de nível 1 é um fluxo separado. [Execute o exemplo do Ibirapuera](../../docs/execucao-local.md#usar-um-geotiff-real-de-temperatura) As duas datas são observações pontuais e as temperaturas se referem à superfície.
