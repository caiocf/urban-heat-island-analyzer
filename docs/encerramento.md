# Encerramento e retomada do projeto

O Urban Heat Island Analyzer fica publicado como uma implementação parcial do projeto final do curso **Kiro for GeoAI — Spec-Driven Geospatial Development**. A versão de encerramento permite importar um GeoTIFF de temperatura da superfície em Celsius, escolher a área e gerar um mapa, um GeoTIFF de saída e um resumo pela CLI. O exemplo validado usa a passagem de 2 de setembro de 2025 do Landsat 8 no entorno do Ibirapuera, em São Paulo. Há também uma demonstração sintética para rodar offline. O autor registrou o consumo de 722 créditos Kiro durante o desenvolvimento com AI-DLC. [Curso na AWS Skill Builder](https://skillbuilder.aws/learn/VRAF2S2B2V/kiro-for-geoai--specdriven-geospatial-development-portugus/CK32YEJ78R) · [Exemplo no README](../README.md#gerar-o-mapa-real-pela-cli) · [Amostras reais e fontes](../examples/sao-paulo-landsat/)

## Arquitetura do projeto final do curso

Este diagrama resume a arquitetura de exemplo da lição **Criação de uma aplicação GeoAI Completa**. A busca da cena Landsat e a consulta ao OpenStreetMap partem da mesma área de interesse e podem ser feitas em paralelo. [Curso na AWS Skill Builder](https://skillbuilder.aws/learn/VRAF2S2B2V/kiro-for-geoai--specdriven-geospatial-development-portugus/CK32YEJ78R)

```text
Área de interesse
  → Landsat (geo-stac) + uso do solo e edificações (geo-vector)
  → Temperatura da superfície (geo-raster)
  → Cruzamento com cobertura do solo (geo-ops)
  → Agregação em células H3 (geo-index)
  → Agrupamento DBSCAN via DuckDB (geo-query)
  → Embeddings Clay v1.5 e busca global de padrões semelhantes
  → Mapa H3, ilhas classificadas e relatório de mitigação
```

## Comparação com o projeto final do curso

| Tema | Projeto final do curso | Estado nesta versão |
| --- | --- | --- |
| Área de entrada | Caixa delimitadora configurável, com Denver como padrão no exemplo. | A CLI aceita `--bbox` e `--geojson`. O exemplo do Ibirapuera é um recorte adicional. |
| Dados Landsat e temperatura | O requisito descreve calcular LST da Banda 10 com correção de emissividade por NDVI. A matriz de arquitetura usa uma coleção de temperatura Landsat de nível 2 como exemplo de catálogo. | O cálculo a partir das bandas de nível 1 está implementado e testado offline. A busca STAC real funciona, e o download autenticado dos ativos continua pendente. O vídeo usa um raster de nível 2 já processado pelo USGS e convertido para Celsius. A CLI importa os valores, recorta a área quando solicitado e gera mapa e estatísticas. |
| Uso do solo e H3 | Recuperar uso do solo e edificações do OpenStreetMap, classificar a cobertura dominante e agregar temperatura em células H3 de resolução 9. | Há módulos de OSM, classificação e agregação H3 com testes locais. Eles ainda precisam ser ligados à CLI. A consulta real ao OSM segue sem validação conclusiva. O mapa atual mostra a grade raster. |
| Detecção de ilhas | Identificar células acima da média mais dois desvios padrão e classificar os agrupamentos. A arquitetura de exemplo usa DBSCAN via DuckDB. | O módulo mantém o limiar e usa componentes conexos por adjacência H3. Essa escolha está registrada nos requisitos locais. A detecção ainda não é chamada na execução normal da CLI. |
| Similaridade global | Gerar embeddings Clay v1.5 para até cinco ilhas e retornar até três correspondências globais por ilha. | O desenho funcional está registrado. A geração de vetores, a pesquisa e a validação de um índice global compatível permanecem pendentes. |
| Saídas finais | A visão geral menciona mapa interativo, lista ordenada e mitigação. A especificação detalha GeoJSON das ilhas, mapa H3 em GeoJSON e relatório de mitigação. | A CLI gera PNG, GeoTIFF, resumo e log. O plano local contempla os GeoJSONs e o mapa estático em PNG. A exportação H3, os polígonos das ilhas, o relatório de mitigação e uma interface interativa ainda estão pendentes. |

O curso demonstra mais operações por servidores MCP. O projeto combina MCPs para descoberta e acesso a dados com processamento local em Python, Rasterio/GDAL, Shapely e H3. O plano local também adotou a construção sequencial por unidades, começando pelo menor fluxo executável de Landsat e temperatura. Consultas de meteorologia e precipitação aparecem nas lições de conectores do curso e ficam fora do escopo do projeto final de ilhas de calor. [Rastreabilidade dos requisitos](../aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/requirements-analysis/requirements.md#rastreabilidade-com-os-requisitos-do-curso) · [Plano de entrega](../aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/delivery-planning/bolt-plan.md)

## Ponto de retomada

1. **Integrar OSM e H3 usando o GeoTIFF real que já está no repositório.** Uma primeira entrega verificável é sair do recorte do Ibirapuera com a cobertura dominante, o mapa H3 e as ilhas em GeoJSON. O agrupamento por adjacência já tem testes e pode ser validado com dados reais.
2. **Validar nível 1 como uma frente separada.** O login M2M foi confirmado, mas a conta usada na demonstração ainda não tinha permissão de download na última verificação. Depois da aprovação, valide o MTL e os pixels obtidos via API antes de integrar a resolução dos links à CLI. O fluxo de importação de nível 2 pode ser usado enquanto isso. [Guia de acesso ao USGS](acesso-usgs.md)
3. **Completar as saídas e validar a base de similaridade.** Use o contrato do projeto para o relatório e a exportação. Para concluir a busca global, verifique se o índice compara vetores da mesma versão, dimensão e tipo de entrada do Clay v1.5. [Contrato do projeto](../aidlc/spaces/default/intents/261211-urban-heat-island-analyz/inception/contract-design/contract-summary.md)

Para retomar o processo formal, consulte o [estado do AI-DLC](../aidlc/spaces/default/intents/261211-urban-heat-island-analyz/aidlc-state.md). Para reproduzir o que está entregue, use o [guia de execução local](execucao-local.md).
