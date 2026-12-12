# Acesso ao USGS e download de cenas Landsat

| Caminho | Dados usados | Estado neste projeto |
| --- | --- | --- |
| CLI com `--demo-synthetic` | Temperaturas geradas em código, mesmo quando as coordenadas são de uma área real. | Executado e validado offline. |
| Amostras de São Paulo | Temperatura de superfície ST_B10 do Landsat 8 Collection 2 Level-2, estimada pelo USGS a partir de observações de satélite. | Seis recortes reais verificados. Podem ser abertos no QGIS ou lidos com Rasterio. A CLI aceita esses GeoTIFFs já em Celsius com `--temperature-geotiff`, sem autenticação. |
| CLI com Landsat Collection 2 Level-1 | Bandas Landsat e metadados de calibração para calcular LST. | Busca de cenas validada. A CLI ainda precisa integrar o download M2M ou aceitar uma cena local para concluir o fluxo com dados reais. |

[Amostras, mapa e fontes de São Paulo](../examples/sao-paulo-landsat/) · [Guia de execução](execucao-local.md)

## 1. Criar a conta e solicitar acesso à API

1. Abra o [cadastro ERS](https://ers.cr.usgs.gov/register/index/), crie a conta, preencha os dados de contato e confirme o e-mail enviado pelo USGS. Na seção sobre uso dos dados, responda conforme sua situação. Neste projeto, o uso foi descrito como estudo pessoal de temperatura da superfície e ilhas de calor.
2. Entre no [portal ERS](https://ers.cr.usgs.gov/), abra **Access Request** e clique em **Request Access**.
3. Em **Access Type**, selecione **Access to EE's Machine to Machine interface (MACHINE)**. Informe a finalidade, os conjuntos e produtos de dados, o volume que você realmente pretende usar, a linguagem de programação e como usará as cenas.
4. Para este projeto, foram informados **Landsat 8 e 9 OLI/TIRS Collection 2 Level-1**, Python e validação de mapas de temperatura da superfície. A estimativa submetida foi de até 100 cenas nos dias de teste. Esse valor descreve a solicitação feita neste projeto. Ajuste a estimativa conforme a sua necessidade.
5. Clique em **Request** e acompanhe a coluna **Status** ou o e-mail do USGS. Na última conferência, em **12/12/2026**, a solicitação deste projeto ainda estava **Pending**. [Instruções oficiais do USGS](https://www.usgs.gov/faqs/how-can-i-bulk-download-usgs-earth-resources-observation-and-science-eros-products)

![Tela Access Controls do ERS, recortada para mostrar apenas onde solicitar acesso](imagens/ers-request-access.png)

*Captura da tela antes do envio da solicitação, com o cabeçalho do perfil fora do recorte.*

## 2. Gerar o token e verificar suas permissões

1. Em **Profile Home → Application Tokens**, clique em **Create Application Token**. Dê um nome ao token, escolha um vencimento e marque **M2M API**.
2. Com o `.env` local já aberto, clique em **Generate Application Token**. O portal exibe o valor por 60 segundos. Guarde-o no arquivo local depois de `USGS_TOKEN=` e preencha também `USGS_USERNAME=` com seu usuário ERS. O `.env` fica fora do Git.
3. Na raiz do projeto, rode o teste isolado abaixo com o Python do setup automatizado. Se instalou com o ambiente simples, use `.venv/bin/python`.

```bash
output/setup-local/analyzer/bin/python scripts/check-usgs-m2m.py
```

O teste deste projeto confirmou o login no endpoint oficial `login-token`. A consulta `permissions` ainda não retornou `download`. O script verifica a autorização e encerra a sessão, sem imprimir o token. [Documentação oficial do token](https://www.usgs.gov/media/files/m2m-application-token-documentation)

## 3. Navegar no EarthExplorer para baixar manualmente

1. Entre no [EarthExplorer](https://earthexplorer.usgs.gov/) com sua conta ERS. Esse fluxo de navegação é separado da API M2M.
2. Em **Search Criteria**, selecione um ponto no mapa ou informe coordenadas. Para repetir a busca do Ibirapuera, use aproximadamente latitude **−23,585** e longitude **−46,654**. Selecione o período desejado. Para reproduzir o exemplo de nível 1, inclua **2 de dezembro de 2026**.
3. Em **Data Sets**, abra **Landsat → Landsat Collection 2 Level-1** e marque **Landsat 8-9 OLI/TIRS C2 L1**. Clique em **Results**.
4. Procure a cena `LC09_L1TP_219076_20261202_20261202_02_T1` e clique em **Download Options**, na própria linha da cena. Se aparecer **Log In To Download Scene**, entre com sua conta primeiro.
5. No diálogo **Download Options**, use **Select Files** para escolher arquivos individuais. Para o cálculo previsto pela CLI, guarde **B4** (vermelho), **B5** (infravermelho próximo), **B10** (térmica), **QA_PIXEL** e os metadados MTL da mesma cena. Se precisar guardar todos os arquivos, o diálogo também oferece **Product Options → Landsat Collection 2 Level-1 Product Bundle**.
6. Clique em **Download All Selected Now** e confirme. Depois, verifique em Downloads se todos os arquivos chegaram. Nesta tentativa, chegamos à confirmação pelo portal. A gravação dos arquivos no disco não foi confirmada. [Guia do EarthExplorer](https://www.usgs.gov/centers/eros/science/earthexplorer-help-index)

O leitor atual da CLI espera `MTL.json`. O seletor de arquivos do EarthExplorer mostrou `MTL.txt` e `MTL.xml` para essa cena. Para processar um download manual na CLI, falta adicionar uma entrada de cena local e tratar o formato MTL que acompanha o download. As amostras de nível 2 já disponíveis no GitHub seguem prontas para visualização e análise em ferramentas geoespaciais.
