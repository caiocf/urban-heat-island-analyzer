# Urban Heat Island Analyzer

Quais superfícies de uma cidade ficam mais quentes em uma imagem de satélite? Este projeto transforma dados Landsat em um mapa de **temperatura da superfície terrestre (LST)**. A proposta é cruzar esse mapa com o uso do solo para localizar concentrações de calor e entender o que existe ao redor delas.

Uma prefeitura poderia usar o mapa para localizar trechos quentes perto de escolas, cruzá-los com a cobertura do solo e priorizar vistorias para avaliar sombra e arborização. A LST mede a temperatura de superfícies como telhados, asfalto e vegetação. Uma avaliação da exposição das pessoas ao calor também precisa considerar temperatura do ar e condições de sombra. O método atual favorece comparações dentro da mesma cena e ainda carece de validação de campo.

## Amostra com dados Landsat reais

A [amostra de São Paulo](examples/sao-paulo-landsat/) compara Ibirapuera, Paulista e Sé em duas passagens do Landsat 8. Ela usa a temperatura de superfície de nível 2 publicada pelo USGS. A CLI pode importar esses recortes e também tem um fluxo separado para calcular LST a partir de cenas de nível 1. O [guia de acesso ao USGS](docs/acesso-usgs.md) mostra como criar a conta, solicitar permissão e navegar no EarthExplorer para baixar uma cena.

### Gerar o mapa real pela CLI

Com o pacote instalado, execute na raiz do projeto. A **entrada** é um GeoTIFF do entorno do Ibirapuera com temperaturas da superfície de uma passagem do Landsat 8 em **2 de setembro de 2025**. A **saída** é `output/ibirapuera-real-cli/lst_temperature.png`.

```bash
.venv/bin/uhi-analyzer \
  --temperature-geotiff examples/sao-paulo-landsat/2025-09-02-ibirapuera.tif \
  --area-name "Ibirapuera, São Paulo" \
  --output-dir output/ibirapuera-real-cli
```

A execução verificada processou **20.850 pixels válidos** e encontrou uma média de **28,39 °C** na superfície. A CLI lê as temperaturas em Celsius já armazenadas no arquivo, sem rede, token ou MCP. [Como recortar e interpretar o mapa](docs/execucao-local.md#usar-um-geotiff-real-de-temperatura)

![Mapa de temperatura da superfície do entorno do Ibirapuera, São Paulo, em 2 de setembro de 2025, gerado pela CLI com dados Landsat 8 de nível 2](docs/ibirapuera-temperatura-real.png)

[Assista à demonstração narrada do Ibirapuera (MP4, 1 min 16 s)](docs/videos/demo-ibirapuera-cli-real.mp4). O vídeo mostra o GeoTIFF de entrada, o comando e como ler a legenda do mapa gerado.

## Executar a demonstração sintética

Na raiz do projeto, com Python 3.12 instalado, use os comandos abaixo no macOS, Linux ou WSL. Depois da instalação, a demonstração roda offline e grava o mapa em `output/demo-synthetic/lst_temperature.png`.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/uhi-analyzer --demo-synthetic --output-dir output/demo-synthetic
```

Para instalar também o Power Pack e gerar a configuração dos MCPs automaticamente, consulte o [setup automatizado](docs/execucao-local.md#setup-automatizado).

### Resultado da demonstração sintética

| Pergunta | Resposta |
| --- | --- |
| Qual foi o teste? | Executamos a CLI em modo sintético, com uma cena gerada localmente. |
| Por que testar assim? | Para verificar se o cálculo de temperatura e a exportação funcionam sem depender de credenciais, servidores ou dados de satélite. |
| Qual era o resultado esperado? | Código de saída `0` e quatro saídas identificadas como sintéticas: mapa PNG, raster GeoTIFF, resumo e log. |
| O que aconteceu? | A execução terminou com código `0`, processou 1.229.923 pixels válidos e gerou os quatro arquivos. |

![Mapa de temperatura gerado pela demonstração com dados sintéticos](docs/demo-sintetica.png)

### Escolher a área de análise

A CLI recebe a área por parâmetros. Sem informar uma área, ela usa uma área padrão em Denver. Escolha uma das duas opções abaixo para testar outra área.

```bash
# Retângulo em graus WGS84, na ordem oeste sul leste norte
.venv/bin/uhi-analyzer --demo-synthetic \
  --bbox -46.675 -23.605 -46.635 -23.565 --output-dir output/demo-bbox

# Polígono definido em um arquivo GeoJSON
.venv/bin/uhi-analyzer --demo-synthetic \
  --geojson docs/area-exemplo.geojson --output-dir output/demo-geojson
```

Os dois comandos usam o mesmo retângulo no entorno do Parque Ibirapuera, em São Paulo, e geram mapas com temperaturas sintéticas. Trocar a área muda o recorte da demonstração. Para obter temperaturas observadas pelo Landsat, siga a [configuração de acesso real](docs/execucao-local.md#3-validar-com-landsat-real).

## Arquitetura do projeto

```text
CLI · área opcional por --bbox ou --geojson
 │
 ├─ GeoTIFF local em Celsius ── leitura e recorte ───────────┐
 ├─ Landsat de nível 1 ── catálogo STAC ── bandas + LST ─────┤
 └─ Demonstração ── bandas sintéticas + cálculo de LST ──────┤
                                                             ▼
                                             Raster de temperatura
                                                             │
                                            PNG, GeoTIFF, resumo e log
```

- **GeoTIFF local:** a CLI importa temperaturas já calculadas e gera o mapa sem rede. Esse é o fluxo verificado com dados reais do Ibirapuera.
- **Landsat de nível 1:** a busca usa `geo-stac` ou o cliente STAC direto. O cálculo usa Rasterio/GDAL e os coeficientes da cena. A busca real foi validada, e o download autenticado dos pixels continua pendente.
- **Demonstração:** a CLI gera bandas localmente e exercita o cálculo com dados sintéticos identificados nas saídas.

Os módulos de OpenStreetMap e detecção H3 já existem. A integração planejada liga esses módulos ao raster de temperatura para gerar o mapa H3 e as ilhas em GeoJSON. A busca global por embeddings é uma etapa posterior. [Nota de encerramento e ponto de retomada](docs/encerramento.md)

Para comparar os dois fluxos, veja também o [diagrama da arquitetura do projeto final do curso](docs/encerramento.md#arquitetura-do-projeto-final-do-curso).

## O projeto precisa de IA para rodar?

**O fluxo de temperatura e detecção usa cálculo geoespacial.** Ler as bandas Landsat, calcular a LST, cruzar com o OpenStreetMap, agregar em H3 e agrupar células quentes são operações executadas por código. Kiro e AI-DLC foram usados no desenvolvimento. Os MCPs funcionam como adaptadores para ferramentas e serviços. Eles podem ser usados pela CLI sem abrir um chat.

**A IA entra na busca por padrões urbanos semelhantes.** O escopo completo prevê embeddings geoespaciais com Clay v1.5 e a busca em um índice compatível. Essa etapa exige acesso a um modelo ou a vetores publicados adequados ao caso, além de uma base de comparação. O contrato prevê preservar mapas e relatório e registrar uma execução parcial se a similaridade estiver indisponível.

| O que você quer rodar | O que precisa |
| --- | --- |
| Demonstração disponível hoje | Python e dependências instaladas. A cena é sintética e a execução é offline. |
| Importar temperaturas Landsat reais de nível 2 | Python, dependências instaladas e um GeoTIFF local com temperaturas já em Celsius. |
| Calcular temperatura com Landsat de nível 1 | O cálculo está implementado e a pesquisa já foi validada via `geo-stac`. O fluxo remoto ainda depende de um caminho de download autenticado confirmado. |
| Análise geoespacial completa, após integração | Os mesmos dados Landsat, uma fonte de uso do solo do OSM via `geo-vector` ou Overpass, e as dependências locais de processamento e H3. O plano inclui mapas, GeoJSON e relatório. |
| Similaridade global, após implementação | Embeddings compatíveis e um índice de referência com cobertura global. Um ambiente hospedado pode exigir credenciais e ter custos próprios. |

## O que foi implementado e o que falta

| Funcionalidade prevista | Estado atual | Para concluir |
| --- | --- | --- |
| Importar e mapear temperatura de nível 2 | GeoTIFFs reais já em Celsius geram PNG, GeoTIFF e resumo sem rede. Verificado no Ibirapuera. | A entrada exige um GeoTIFF de temperatura já convertido e georreferenciado. |
| Selecionar cena e calcular LST | A CLI produz PNG, GeoTIFF, resumo e log. A sonda encontrou uma cena real via MCP. | Validar o download autenticado do MTL e dos pixels e executar o cálculo sobre a cena real. |
| Cruzar a temperatura com uso do solo | Adaptadores MCP e Overpass e módulo de uso do solo com testes locais. | Validar a consulta real e chamar o módulo pela CLI. |
| Detectar ilhas de calor em H3 | Agregação, limiar e agrupamento de células vizinhas implementados e testados como módulo. | Integrar à CLI, verificar com dados reais e exportar o mapa H3 e as ilhas em GeoJSON. |
| Buscar padrões urbanos semelhantes | Desenho funcional registrado no AI-DLC. | Confirmar modelo e índice compatíveis, implementar e testar a busca. |
| Produzir relatório final | O resumo do cálculo de LST já é gerado. | Integrar os resultados, a procedência dos dados, as sugestões de mitigação e o estado da similaridade no relatório. |

O [guia de execução local](docs/execucao-local.md) explica como configurar credenciais para uma execução real, o papel e os custos de cada MCP e como retomar o desenvolvimento com o AI-DLC.

**Status de encerramento.** O projeto fica publicado como uma implementação parcial do lab, com uma demonstração reproduzível usando temperaturas Landsat reais. A [nota de encerramento](docs/encerramento.md) compara a entrega com o projeto final do curso e registra as pendências para quem quiser evoluir o código.

## Origem e experiência de desenvolvimento

O projeto nasceu de um lab do curso [Kiro for GeoAI — Spec-Driven Geospatial Development (Português)](https://skillbuilder.aws/learn/VRAF2S2B2V/kiro-for-geoai--specdriven-geospatial-development-portugus/CK32YEJ78R), da AWS Skill Builder. O desenvolvimento usou o fluxo Classic do **AI-DLC**, com requisitos, desenho e construção registrados por unidade de trabalho no **Kiro**. O autor registrou o consumo de **722 créditos Kiro** até a interrupção.

Os servidores MCP estudados vêm do [Geospatial Kiro Power Pack da AWS Samples](https://github.com/aws-samples/sample-geospatial-kiro-power-pack). O [relato da experiência](aidlc/spaces/default/intents/261211-urban-heat-island-analyz/relato-kiro.md) detalha o que foi entregue, onde o trabalho parou e as pendências de retomada.

### Meteorologia e clima no Power Pack

O Power Pack também oferece o MCP `geo-weather-climate`, que consulta observações de **temperatura e precipitação** em fontes como Open-Meteo e NOAA/NWS. Esses dados poderiam contextualizar uma cena térmica, por exemplo, mostrando a temperatura do ar ou a precipitação observada na região. Essa capacidade pertence ao Power Pack e está fora do fluxo implementado neste analisador. [Catálogo do Power Pack](https://github.com/aws-samples/sample-geospatial-kiro-power-pack#readme)

Para conhecer a metodologia, as fases, a instalação e a comparação com Specs do Kiro, veja o [guia do AI-DLC](docs/ai-dlc/).

Os arquivos de workflow versionados em `.kiro/` vêm do [AI-DLC Workflows](https://github.com/awslabs/aidlc-workflows), distribuído sob MIT-0. O setup gera o `mcp.json` específico de cada máquina.
