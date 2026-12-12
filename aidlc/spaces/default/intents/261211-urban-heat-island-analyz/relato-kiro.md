# Desenvolvimento do Urban Heat Island Analyzer com Kiro e AI-DLC

O lab que deu origem ao projeto faz parte do curso [Kiro for GeoAI — Spec-Driven Geospatial Development (Português)](https://skillbuilder.aws/learn/VRAF2S2B2V/kiro-for-geoai--specdriven-geospatial-development-portugus/CK32YEJ78R), da AWS Skill Builder.

O projeto começou no Kiro com o fluxo Classic do AI-DLC. A proposta era calcular temperatura da superfície terrestre (LST) com Landsat, cruzar os resultados com uso do solo do OpenStreetMap, identificar ilhas de calor em uma grade H3 e buscar padrões urbanos semelhantes com embeddings geoespaciais.

O desenvolvimento no Kiro foi interrompido quando acabaram os créditos. O consumo total informado pelo autor foi de **722 créditos Kiro**. Esse número registra o consumo acumulado informado, sem estimativa monetária ou discriminação por etapa.

## Onde o trabalho parou

| Unidade | Entrega encontrada | Pendência |
| --- | --- | --- |
| U1 · Landsat e LST | CLI, seleção de cena, cálculo, PNG, GeoTIFF, log e resumo. Demonstração sintética executada com sucesso. | Validar acesso autenticado ao MTL e aos pixels e executar a CLI com uma cena real. |
| U2 · OpenStreetMap | Módulo de uso do solo e edificações com adaptadores MCP e Overpass, testes com respostas de exemplo. | Validar um backend real e ligar o módulo à CLI. |
| U3 · Ilhas de calor | Agregação H3, classificação de cobertura e agrupamento de células quentes, com testes locais. | Ligar ao fluxo principal e verificar o resultado com LST e OSM reais. |
| U4 · Similaridade | Especificação funcional, entidades e regras. O estado do AI-DLC indica desenho funcional em andamento. | Confirmar a disponibilidade do Clay v1.5 e de um índice global compatível, implementar e testar a busca. |
| U5 · CLI completa e relatório | Contratos e plano de entrega. A CLI executa o fluxo de LST da U1. | Orquestrar as etapas, exportar mapa H3 e ilhas em GeoJSON e produzir o relatório final com procedência, limitações, mitigação e estado da similaridade. |

Na auditoria de retomada, 333 testes passaram e três integrações foram puladas. A cobertura de linhas foi de 96,82%. Black e Ruff passaram no ambiente local com Python 3.15. A demonstração produziu PNG, GeoTIFF, log e resumo com identificação de origem sintética. A busca STAC pública foi observada durante o trabalho anterior. O acesso autenticado a pixels Landsat e a obtenção real de dados do OpenStreetMap seguem pendentes.

## Como retomar sem comprar créditos adicionais do Kiro

1. Usar o [estado do AI-DLC](aidlc-state.md) e o [plano de entrega](inception/delivery-planning/bolt-plan.md) como ponto de retomada. Verificar uma área pequena com a sonda Landsat quando houver um token USGS e com o teste real do OpenStreetMap.
2. Verificar se Clay v1.5 e um índice global compatível estão acessíveis dentro do orçamento. O contrato prevê preservar as saídas geoespaciais e registrar execução parcial quando a similaridade estiver indisponível.
3. Entregar um comando que execute LST, uso do solo e detecção e grave PNG, mapa H3 e ilhas em GeoJSON, além do relatório. Verificar a execução sintética inteira e registrar a evidência de execução real quando disponível.
4. Preparar a publicação revisando o conteúdo a versionar, em especial registros do AI-DLC, configurações locais e qualquer dado ou credencial. Definir a licença do código e preservar os créditos das fontes de dados. O README público deve indicar o nível de validação alcançado.

O registro de requisitos e contratos permitiu localizar a interrupção e identificar o código reaproveitável. As integrações puladas mostram a principal lacuna do experimento: a cobertura da suíte local mede o código exercitado, enquanto a validade do fluxo depende também de respostas, credenciais e dados dos serviços externos.


## Verificação do Power Pack na retomada

A cópia local do Power Pack respondeu ao handshake MCP nos oito servidores configurados: `geo-stac`, `geo-vector`, `geo-ops`, `geo-foundation-models`, `geo-raster`, `geo-index`, `geo-query` e `geo-embedding-search`. O smoke test também executou operações locais de reprojeção, indexação e armazenamento de um vetor de teste. As consultas reais de Landsat e OSM continuam pendentes, assim como a configuração de um modelo e um índice de similaridade reais.

O [guia local](../../../../../docs/execucao-local.md) documenta a instalação reproduzível proposta e as funções de cada MCP. O registro original dos comandos de instalação não foi recuperado.


## Validação do setup automatizado

Em macOS arm64 e Python 3.12.16, uma cópia sem Power Pack executou o clone automático, instalou os pacotes em ambientes novos e gerou o TOML e o JSON com os caminhos locais. Os dois servidores requeridos pelo setup responderam. O analisador concluiu a demonstração com código `0` e a suíte local passou com 333 testes. Foi necessário alinhar o cliente do analisador com a API MCP 1 usada pelos servidores do Power Pack.

A sonda consultou o LandsatLook via `geo-stac` e encontrou a cena `LC09_L1TP_033033_20261211_20261211_02_T1` com 24 ativos. A falta de `USGS_TOKEN` impediu validar o MTL e os pixels. A tentativa de consulta real ao OpenStreetMap ultrapassou o limite de 30 segundos da verificação.
