# Guia de execução local

Use Python 3.12 (versão da CI), Git para clonar os repositórios e internet para a primeira instalação. Os comandos principais usam Bash ou Zsh no macOS e Linux. No Windows, use WSL com Python 3.12 ou adapte `.venv/bin/python` para `.venv\Scripts\python.exe` no PowerShell.

## 1. Instalar o analisador e executar a demonstração

Se você abriu o projeto a partir do GitHub, copie a URL HTTPS do botão **Code** e substitua `URL_DO_ANALISADOR` abaixo. Se já tem a pasta, abra o terminal nela e comece pela criação do ambiente.

```bash
git clone URL_DO_ANALISADOR urban-heat-island-analyzer
cd urban-heat-island-analyzer
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/uhi-analyzer --demo-synthetic --output-dir output/demo-synthetic
```

Abra `output/demo-synthetic/lst_temperature.png`. Confira também `run_summary.md`, `run.log` e o GeoTIFF em `work/<run_id>/`. O resultado esperado é código de saída `0`, origem `synthetic` no resumo e o aviso de dados sintéticos no mapa. Após a instalação, esta etapa roda offline e dispensa contas, tokens e servidores MCP.

### Escolher a área de análise

Informe a área no comando com **uma** das opções. Para `--bbox`, use quatro coordenadas em graus WGS84 na ordem oeste, sul, leste, norte. Para `--geojson`, passe o caminho de um arquivo com um polígono. Dentro do GeoJSON, cada ponto usa a ordem **longitude, latitude**. Se você omitir as duas opções, a CLI usa a área padrão de Denver.

```bash
.venv/bin/uhi-analyzer --demo-synthetic \
  --bbox -46.675 -23.605 -46.635 -23.565 --output-dir output/demo-bbox

.venv/bin/uhi-analyzer --demo-synthetic \
  --geojson docs/area-exemplo.geojson --output-dir output/demo-geojson
```

O [GeoJSON de exemplo](area-exemplo.geojson) descreve o mesmo retângulo no entorno do Parque Ibirapuera, em São Paulo. Esse recorte é uma área de demonstração e as temperaturas são geradas pelo modo sintético. [Referência de localização](https://memorialdaresistenciasp.org.br/lugares/parque-do-ibirapuera/) Cada comando grava seu mapa `lst_temperature.png` e o resumo no diretório informado. Se você instalou com o setup automatizado, use `output/setup-local/analyzer/bin/uhi-analyzer` no lugar de `.venv/bin/uhi-analyzer`.

```bash
.venv/bin/python -m pytest -m "not integration" -p no:cacheprovider
```

### Usar um GeoTIFF real de temperatura

O exemplo abaixo usa um recorte do entorno do **Ibirapuera, em São Paulo**, da passagem de **02/09/2025**. O arquivo contém dados Landsat 8 Collection 2 Level-2 convertidos para Celsius e com a máscara de qualidade já aplicada. O comando pode ser reproduzido offline depois de instalar o analisador.

```bash
.venv/bin/uhi-analyzer \
  --temperature-geotiff examples/sao-paulo-landsat/2025-09-02-ibirapuera.tif \
  --area-name "Ibirapuera, São Paulo" \
  --output-dir output/ibirapuera-real-cli
```

Abra `output/ibirapuera-real-cli/lst_temperature.png`. O título indica a área e a data da aquisição. As cores mais claras indicam temperaturas de superfície mais altas nesta imagem. O resumo identifica a cena e a origem real dos dados, e o GeoTIFF em `work/<run_id>/lst_celsius.tif` preserva a grade e a máscara da entrada quando você usa a extensão inteira. O teste verificou **20.850 pixels válidos**, com temperaturas de **23,21 a 34,50 °C** e média de **28,39 °C**.

Se quiser limitar a análise ao interior do raster, acrescente `--bbox OESTE SUL LESTE NORTE` ou `--geojson ARQUIVO`. Sem essas opções, a CLI usa todo o GeoTIFF. Se a área informada extrapolar o raster, a CLI analisa apenas a interseção. O arquivo deve ter uma banda, sistema de coordenadas definido, grade orientada ao norte e metadados com a unidade Celsius. Para usar o produto bruto ST_B10, converta os valores digitais e trate a máscara de qualidade antes de importá-lo. [Recortes e referências](../examples/sao-paulo-landsat/)

## 2. Instalar o Power Pack para usar MCP

MCP permite que a aplicação acione ferramentas de outro processo. O analisador usa o [Geospatial Kiro Power Pack](https://github.com/aws-samples/sample-geospatial-kiro-power-pack) por entrada e saída padrão. Ele inicia o processo quando precisa da ferramenta, então o aplicativo Kiro pode ficar fechado.

### Setup automatizado

Instale [uv](https://docs.astral.sh/uv/getting-started/installation/) e Git. Com internet disponível para baixar o Python e os pacotes, execute na raiz do analisador:

```bash
bash scripts/setup-local.sh
```

O script usa o Power Pack da pasta irmã `../sample-geospatial-kiro-power-pack`, se ela existir. Em uma máquina sem essa pasta, ele clona o Power Pack em `output/setup-local/` e seleciona a revisão `b0e30021b1f5a79815ca4648fdd08e941619407e`. Se o clone estiver em outro lugar, passe o caminho uma vez:

```bash
bash scripts/setup-local.sh "/caminho/para/sample-geospatial-kiro-power-pack"
```

O comando cria dois ambientes isolados em `output/setup-local/`, instala o analisador, prepara os pacotes editáveis de `geo-common`, `geo-stac` e `geo-vector`, verifica o handshake dos MCPs e executa a demonstração. O mapa fica em `output/setup-local/demo/lst_temperature.png`. Por padrão usa Python 3.12. Para usar outro interpretador compatível, informe seu caminho em `UHI_PYTHON` antes da primeira execução.

**Validação em macOS arm64 com Python 3.12.16.** Uma cópia sem o Power Pack clonou o repositório automaticamente e instalou os pacotes em ambientes novos. Os dois MCPs responderam, os caminhos gerados funcionaram inclusive em uma pasta com espaços e a CLI gravou as quatro saídas sintéticas com código `0`. A suíte local passou com 333 testes. A sonda com o TOML gerado encontrou uma cena real no catálogo Landsat e parou na ausência de `USGS_TOKEN`, antes de ler o MTL e os pixels. O cliente usa MCP 1, a série suportada pelo Power Pack.

### Configuração gerada dos MCPs

**Em um clone novo, rode `bash scripts/setup-local.sh` para gerar os arquivos MCP antes de usar o backend `mcp`.** A pasta versionada `.kiro/` traz o workflow, e os caminhos locais dos servidores são gerados pelo setup. Se você já rodou o script e os dois arquivos abaixo existem, pode reaproveitá-los enquanto os caminhos continuarem válidos.

O script gera dois arquivos com os **caminhos absolutos** dos executáveis da máquina, inclusive se a pasta tiver espaços:

- `output/setup-local/mcp.toml` é a configuração usada pela CLI com `--config`. Para executar o analisador, basta esse TOML. O Power Pack roda como subprocesso.
- `output/setup-local/mcp.json` tem as mesmas entradas no formato do Kiro. Se quiser usar os servidores pelo chat do Kiro, copie esse arquivo para `.kiro/settings/mcp.json` em um workspace que ainda não tenha configuração. Se você já usa outros MCPs, incorpore as duas entradas de `mcpServers` ao arquivo existente para preservá-los. Nenhum caminho precisa ser digitado à mão.

Esses arquivos valem para a máquina que os gerou. Depois de mover o projeto, execute o setup novamente. A execução de demonstração verifica o cálculo local e o smoke test confirma que os processos MCP respondem. Consultas a provedores reais são verificações separadas.

Para uma execução real **sem Power Pack**, use um TOML com apenas as seguintes linhas. A seleção consulta o catálogo STAC diretamente. A credencial de download continua necessária.

```toml
[backend]
stac = "direct"
raster = "direct"
```

### O que cada MCP faz e quando pode custar

| MCP configurado no projeto | O que resolve | Uso no analisador e custos |
| --- | --- | --- |
| `geo-stac` | Encontra cenas de satélite por área, data e coleção em catálogos STAC. | Backend padrão de busca real, com alternativa direta. O catálogo público do LandsatLook pode ser consultado sem token. O download usa conta ERS e token USGS, sem cobrança pelos dados via USGS. [Acesso Landsat](https://www.usgs.gov/landsat-missions/landsat-data-access) |
| `geo-vector` | Busca feições vetoriais, como polígonos de uso do solo e edificações do OSM. | Adaptador implementado e testado com exemplos. A CLI ainda não chama essa etapa. A Overpass pública dispensa chave e aplica limites de uso. [Limites da Overpass](https://dev.overpass-api.de/overpass-doc/en/preface/commons.html) |
| `geo-ops` | Reprojeta geometrias e executa operações espaciais, como interseção e buffer. | Fora da CLI. O código atual usa PyProj e Shapely localmente. As operações locais do MCP dispensam conta. |
| `geo-raster` | Lê janelas de rasters remotos e faz operações entre bandas. | A CLI usa Rasterio/GDAL diretamente para acessar Landsat com autenticação. O MCP pode ler fontes públicas ou privadas, conforme acesso e eventual cobrança da origem. |
| `geo-index` | Converte coordenadas para índices espaciais e opera sobre células. | A detecção implementada usa a biblioteca H3 em Python. O servidor é opcional para conferência local e dispensa conta. |
| `geo-query` | Consulta dados geoespaciais com SQL. | Fora da CLI. DuckDB Spatial é opção local no Power Pack. Athena exige conta AWS e pode cobrar por consultas e uso de S3. [Preços do Athena](https://aws.amazon.com/athena/pricing/) |
| `geo-foundation-models` | Gera ou consulta embeddings geoespaciais. | Integração planejada. O modo padrão tem um substituto demonstrativo. Vetores reais do Clay dependem de fonte ou backend compatível. Um endpoint remoto pode exigir conta, credencial e cobrança por hospedagem e inferência. [Preços do SageMaker AI](https://aws.amazon.com/sagemaker-ai/pricing/) |
| `geo-embedding-search` | Armazena embeddings e busca vetores semelhantes. | Integração planejada. Memória e LanceDB são opções locais do Power Pack. OpenSearch hospedado pode exigir conta e cobrar por capacidade e armazenamento. Instalar o servidor não fornece um índice global de cidades. [Preços do OpenSearch](https://aws.amazon.com/opensearch-service/pricing/) |
| `geo-weather-climate` | Consulta observações meteorológicas, como temperatura e precipitação. | Capacidade adicional do Power Pack. O setup do analisador não instala esse MCP. O Power Pack usa Open-Meteo por padrão, oferece NOAA/NWS e documenta credenciais opcionais para NOAA CDO. [Catálogo do Power Pack](https://github.com/aws-samples/sample-geospatial-kiro-power-pack#readme) |

As opções hospedadas da tabela pertencem ao Power Pack e não foram implementadas neste analisador. Os 722 créditos Kiro se referem ao desenvolvimento. A CLI demonstrada não provisiona serviços AWS nem usa o [bucket Landsat com cobrança ao requisitante](https://www.usgs.gov/landsat-missions/landsat-commercial-cloud-data-access). [Catálogo e configuração do Power Pack](https://github.com/aws-samples/sample-geospatial-kiro-power-pack#readme)

## 3. Validar com Landsat real

Veja o [passo a passo ilustrado de conta ERS, acesso M2M e download manual no EarthExplorer](acesso-usgs.md).

**Resultado da validação de nível 1.** A sonda encontrou uma cena no catálogo público via `geo-stac`. Ao enviar o token de aplicação diretamente ao arquivo MTL no LandsatLook, o servidor redirecionou para o login. O mesmo token autenticou no endpoint oficial da API M2M em um teste separado, mas a conta ainda não tinha permissão de download. Para gerar um mapa real hoje, use o [GeoTIFF de nível 2 do Ibirapuera](#usar-um-geotiff-real-de-temperatura).

1. Crie sua conta no [cadastro do USGS EROS Registration System](https://ers.cr.usgs.gov/register). Entre no [portal ERS](https://ers.cr.usgs.gov/) e gere um **Application Token** na seção **Application Tokens**. O USGS documenta o envio desse token ao endpoint `login-token` da API M2M. A sonda atual testa separadamente a hipótese de uso como Bearer no LandsatLook. [Documentação do token USGS](https://www.usgs.gov/media/files/m2m-application-token-documentation)
2. Na raiz do analisador, se ainda não existir um `.env`, execute `cp .env.example .env`. Abra `.env` localmente e preencha a linha abaixo com o valor gerado. O arquivo que vai ao GitHub é o [modelo sem credencial](../.env.example). O `.gitignore` exclui o `.env` local.

   ```dotenv
   USGS_TOKEN=cole_aqui_o_token_gerado_no_ERS
   ```

3. Para repetir o teste direto do LandsatLook, rode a sonda com o TOML gerado. Se preferiu o backend STAC direto, use o TOML e o Python da sua instalação.

```bash
output/setup-local/analyzer/bin/python -m urban_heat_island.probe --config output/setup-local/mcp.toml
```

Se a sonda confirmar a leitura dos coeficientes MTL e da janela de 16 × 16 pixels, execute a CLI sobre uma área da cena.

```bash
output/setup-local/analyzer/bin/uhi-analyzer --config output/setup-local/mcp.toml \
  --bbox -105.00 39.74 -104.96 39.78 --reference-date 2026-12-11 \
  --output-dir output/landsat-real
```

Se a sonda redirecionar para o login, use o diagnóstico M2M abaixo para verificar separadamente a credencial e a permissão de download. Se a CLI não encontrar uma cena elegível, confira a área, a data de referência e os critérios de cobertura e nuvens.

### Referências para evoluir as integrações

Para testar apenas a autenticação M2M, solicite acesso no ERS e preencha `USGS_USERNAME` e `USGS_TOKEN` no `.env` local. Rode `output/setup-local/analyzer/bin/python scripts/check-usgs-m2m.py` na raiz, ou use `.venv/bin/python` se instalou sem o setup. O script consulta a permissão de download pela API oficial e encerra a sessão. Um login bem-sucedido confirma a credencial da API M2M. O caminho de download da CLI ainda precisa ser integrado a essa API. [Documentação do token M2M](https://www.usgs.gov/media/files/m2m-application-token-documentation)

Em uma verificação real, o endpoint `login-token` aceitou a credencial e o endpoint `permissions` retornou uma lista sem a permissão `download`. A obtenção dos arquivos via M2M ficou pendente. No perfil ERS, use **Access Request → Request Access → M2M API** e aguarde a aprovação antes de repetir o teste. [Instrução oficial para solicitar acesso](https://www.usgs.gov/faqs/how-can-i-bulk-download-usgs-earth-resources-observation-and-science-eros-products)

- **Landsat autenticado.** Use a documentação de acesso aos produtos e o suporte EROS para verificar qual credencial o endpoint dos ativos aceita. Registre o resultado da sonda e, se a autenticação atual não funcionar, avalie a API M2M como caminho de evolução. [Acesso a dados Landsat](https://www.usgs.gov/landsat-missions/landsat-data-access) · [Suporte EROS](https://www.usgs.gov/centers/eros/science/eros-user-services)
- **Embeddings com Clay.** O exemplo local do Power Pack é o ponto de partida para verificar pesos, dados de entrada e compatibilidade com o índice. Se o backend escolhido precisar acessar recursos autenticados do Hugging Face, crie sua conta e um token de leitura e disponibilize-o como `HF_TOKEN` no ambiente do servidor que o utiliza. Esse backend e essa credencial ainda não foram integrados nem testados no analisador. [Exemplo Clay local](https://github.com/aws-samples/sample-geospatial-kiro-power-pack/tree/main/examples/clay-local-backend) · [Cadastro Hugging Face](https://huggingface.co/join) · [Criação de tokens](https://huggingface.co/settings/tokens)
- **Índice hospedado.** Se a implementação futura optar pelo Amazon OpenSearch, crie uma conta AWS e configure a URL e a autenticação conforme o backend escolhido. O Power Pack documenta `OPENSEARCH_URL` e, para autenticação por usuário e senha, `OPENSEARCH_USERNAME` e `OPENSEARCH_PASSWORD` no ambiente do servidor. A integração hospedada e a base de referência global ainda precisam ser implementadas e testadas. [Criar conta AWS](https://docs.aws.amazon.com/accounts/latest/reference/manage-acct-creating.html) · [Controle de acesso no OpenSearch](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/ac.html) · [Configuração do Power Pack](https://github.com/aws-samples/sample-geospatial-kiro-power-pack#readme)

## 4. Testar OpenStreetMap separadamente

Para testar via MCP, use o TOML gerado. A variante Overpass pública dispensa o Power Pack e usa o ambiente da instalação simples. Execute apenas a variante desejada.

```bash
UHI_RUN_REAL_OSM=1 UHI_CONFIG=output/setup-local/mcp.toml \
  output/setup-local/analyzer/bin/python -m pytest tests/integration/test_real_osm.py -m integration
UHI_RUN_REAL_OSM=1 UHI_REAL_OSM_BACKEND=overpass \
  .venv/bin/python -m pytest tests/integration/test_real_osm.py -m integration
```

O teste espera uma camada real e completa, no sistema de coordenadas de destino e com registro das consultas. Sem `UHI_RUN_REAL_OSM=1`, ele é pulado. Na validação deste setup, a tentativa de consulta real via `geo-vector` excedeu o limite de 30 segundos da verificação. O resultado ficou pendente. Dados © colaboradores do [OpenStreetMap](https://www.openstreetmap.org/copyright).


## 5. Retomar o trabalho pelo AI-DLC (opcional)

Para instalar o analisador, rodar a CLI, executar testes ou ler o histórico, siga as seções anteriores. A pasta versionada `aidlc/` guarda requisitos, decisões e estado do trabalho. A pasta `.kiro/` inclui os arquivos compartilhados do workflow. O `.kiro/settings/mcp.json` é específico de cada máquina e fica fora do Git. O executável `aidlc` e seu runtime são necessários somente para conduzir o workflow pelo framework.

### Instalar e configurar para o Kiro

1. Instale o Kiro IDE ou o Kiro CLI e entre na sua conta. Este projeto usou o Kiro IDE ou o modo v3 do Kiro CLI. [Guia oficial do Kiro](https://awslabs.github.io/aidlc-workflows/guide/harnesses/kiro/)
2. Instale o executável e o runtime do AI-DLC com o instalador oficial. No macOS, Linux ou WSL, use os comandos abaixo. Para Windows nativo, siga as instruções do instalador PowerShell. [Instalação oficial](https://awslabs.github.io/aidlc-workflows/guide/18-install-and-lifecycle/)

   ```bash
   aidlc_install_dir="$(mktemp -d)"
   curl -fsSL https://github.com/awslabs/aidlc-workflows/releases/latest/download/install.sh \
     -o "$aidlc_install_dir/install.sh"
   sh "$aidlc_install_dir/install.sh"
   ```

3. Feche completamente o Kiro e reabra o terminal para carregar o `PATH`. Na raiz do analisador, confira a instalação e use a prévia para verificar se o runtime exige atualizar os arquivos de `.kiro/`. Confira seus ajustes locais de MCP antes de aplicar uma atualização.

   ```bash
   command -v aidlc
   aidlc doctor
   aidlc config --harness kiro --dry-run
   ```

   Para aplicar o setup do Kiro após revisar a prévia, execute:

   ```bash
   aidlc config --harness kiro
   aidlc doctor
   ```

4. No Kiro IDE, abra a pasta e selecione o agente **aidlc** no painel de chat. No Kiro CLI, rode `kiro-cli --v3` na raiz. Em ambos, rode `/aidlc --doctor` no chat. Depois, consulte o [estado registrado](../aidlc/spaces/default/intents/261211-urban-heat-island-analyz/aidlc-state.md) antes de retomar com `/aidlc`. O checkpoint desta cópia está no desenho funcional de similaridade (U4). Os cursores ativos são locais e podem estar ausentes em um clone. [Guia oficial do Kiro](https://awslabs.github.io/aidlc-workflows/guide/harnesses/kiro/)

### Usar outro ambiente

A pasta `aidlc/` pode acompanhar o projeto ao trocar de ambiente. Na raiz, troque `kiro` pelo identificador do ambiente desejado em `aidlc config --harness`. Exemplos incluem `codex`, `claude`, `cursor`, `opencode` e `copilot`. Cada um tem seu modo de ativação. No Codex CLI, por exemplo, use `$aidlc`. Consulte os requisitos e o procedimento da ferramenta escolhida. [Guia oficial de configuração](https://awslabs.github.io/aidlc-workflows/guide/01-getting-started/)

Retomar com um agente do Kiro pode consumir créditos conforme a conta e o plano. O [relato do projeto](../aidlc/spaces/default/intents/261211-urban-heat-island-analyz/relato-kiro.md) também serve como ponto de retomada para quem prefere trabalhar diretamente no código.

## Referência técnica

### Uso

```bash
# Área padrão (Denver), data de referência de hoje (UTC)
.venv/bin/uhi-analyzer

# Área, data e saída informadas
.venv/bin/uhi-analyzer --bbox -105.00 39.74 -104.96 39.78 --reference-date 2026-12-11 --output-dir output

# Área em GeoJSON, configuração em TOML
.venv/bin/uhi-analyzer --geojson area.geojson --config config.toml
```

Opções: `--temperature-geotiff ARQUIVO` para um raster de temperatura local, `--area-name NOME` para identificá-lo no mapa, `--bbox OESTE SUL LESTE NORTE`, `--geojson ARQUIVO` (exclusivo com `--bbox`), `--reference-date AAAA-MM-DD`, `--config ARQUIVO`, `--output-dir DIRETORIO` (padrão `./output`), `--demo-synthetic`. Precedência: CLI, depois TOML, depois padrão. Segredos não são aceitos no TOML.

A cena é a mais recente com menos de 20% de nuvens e que cobre toda a área, na janela de 16 dias; sem cena, a de 30 dias. Sem cena nas duas, a execução falha informando área, datas e limite.

#### Códigos de saída

| Código | Significado |
|---|---|
| 0 | Sucesso: PNG e resumo gravados |
| 1 | Falha de etapa (inclui nenhum pixel válido e credencial ausente). O resumo é gravado se a área já era válida |
| 2 | Uso inválido ou área inválida. Nada é gravado |
| 3 | Reservado (execução parcial de um Unit futuro, não usado) |

#### Arquivos de saída (em `--output-dir`)

- `lst_temperature.png`: mapa de 1200 por 900 px, legenda `LST (°C)`, título com cena e data, rodapé com bbox e `run_id`. Não é gerado sem pixel válido (e um PNG de execução anterior é removido).
- `run_summary.md`: campos da execução, estatísticas em °C (ou "indisponível"), contagem de pixels por motivo de máscara, tempos, procedência e a nota de método.
- `run.log`: log da execução (existe só depois da área validada).
- `work/<run_id>/lst_celsius.tif`: raster local de LST.
- `.gitignore` interno com `*`, para nada ser commitado por engano.

#### Limitações científicas

LST de uma banda, sem correção atmosférica, refletância do topo da atmosfera, emissividade só pelo NDVI e sem validação de campo. Use para comparar áreas da mesma cena, não como temperatura absoluta calibrada (ver `method_note` no resumo).

### OpenStreetMap (uso do solo e edificações, Unit U2)

O `LandCoverProvider` (`src/urban_heat_island/land_cover.py`) busca polígonos de uso do solo e edificações do OpenStreetMap em partes, sem duplicatas, classifica cada feição (`residential`, `commercial`, `industrial`, `vegetation`, `water`, `agriculture`, `building`, `other`), recorta pela área e reprojeta para o CRS dos dados térmicos. A camada só é devolvida completa: se uma parte falha ou excede o limite na profundidade máxima, a etapa `land-cover` falha com o registro das partes em vez de truncar em silêncio. **Ele ainda não é chamado pela CLI**: a integração ao fluxo completo vem no Unit U5 (`wiring.build_land_cover_provider` já existe para isso).

#### Configuração do módulo (TOML)

```toml
[backend]
vector = "mcp"          # padrão: servidor MCP geo-vector. Use "overpass" para a Overpass API direta
# overpass_url = "https://overpass-api.de/api/interpreter"

[land_cover]
tile_size_deg = 0.01            # tamanho de cada parte, em graus
max_features = 2000             # limite de feições por pedido
max_subdivision_depth = 4       # quantas vezes uma parte pode ser dividida em 4
max_requests_per_layer = 2000   # teto de chamadas por camada (acima dele a etapa falha)
```

O servidor `geo-vector` é descoberto em `.kiro/settings/mcp.json` (como o `geo-stac`) ou na seção `[mcp.geo-vector]` do TOML. Sem custo de nuvem: a Overpass pública e o `geo-vector` são gratuitos, e nenhuma credencial é usada. Os dados são © colaboradores do OpenStreetMap (ODbL).

### Detecção de ilhas de calor (Unit U3)

`HeatIslandDetector` (`src/urban_heat_island/heat_islands.py`) é cálculo local, sem rede nem credencial:

1. agrega os pixels válidos da LST em células H3 de resolução 9 (média em precisão dupla; células sem pixel válido ficam fora e são contadas em `excluded_cell_count`);
2. calcula a cobertura de cada célula sem dupla contagem (edificação, depois as demais classes em ordem alfabética; o restante é `unclassified`) e a participação em área por classe (`cover_shares`, soma 1);
3. marca como quente a célula com LST média estritamente maior que a média mais 2 desvios padrão (populacional);
4. agrupa as células quentes vizinhas (distância H3 1) em ilhas, calcula área, LST média ponderada, LST máxima, cobertura dominante e centroide, e ordena por área, LST média e identificador.

Com menos de 30 células válidas ou desvio zero o limiar não é confiável: o estado é `threshold_unreliable`, as células são preservadas e nenhuma ilha é formada. Sem célula quente o estado é `no_islands_detected`.

```toml
[detection]
h3_resolution = 9      # fixo em 9 (qualquer outro valor é recusado)
min_valid_cells = 30   # abaixo disso o limiar é considerado não confiável
```

Se a LST ou o uso do solo vier de dados sintéticos, o resultado é `synthetic` e leva o rótulo **SINTÉTICO, NÃO É OBSERVAÇÃO DE SATÉLITE** (`DetectionResult.label`). A U3 não grava arquivos (isso é da U5) e a CLI ainda não a chama: a ligação está em `wiring.detect_heat_islands`. Nenhuma validação com dados reais foi feita (ADR-011).

### Desenvolvimento e testes

```bash
.venv/bin/python -m pytest tests -m "not integration" -p no:cacheprovider
.venv/bin/python -m pytest tests -m "not integration" --cov=urban_heat_island --cov-report=term-missing --cov-fail-under=80 -p no:cacheprovider
.venv/bin/python -m black --check src tests
.venv/bin/python -m ruff check src tests
```

O piso de cobertura é de 80% de linhas em `src/urban_heat_island` (`fail_under = 80` em `pyproject.toml`, nunca reduzido). `HYPOTHESIS_PROFILE=extended` roda as propriedades com 1.000 exemplos. Hooks: `.pre-commit-config.yaml` (Black, Ruff, detect-secrets, arquivos grandes). CI: `.github/workflows/ci.yml`.
