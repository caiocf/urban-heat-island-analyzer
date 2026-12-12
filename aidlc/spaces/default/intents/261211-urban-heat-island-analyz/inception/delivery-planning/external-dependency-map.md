# Mapa de Dependências Externas — Urban Heat Island Analyzer

## Sources

- [Q3] Mapa de dependências externas aprovado, com os esclarecimentos da pessoa.
- `bolt-plan.md`, `contract-summary.md` (C11) e `decisions.md` (ADR-004, ADR-007, ADR-008, ADR-009, ADR-010).

Nenhum atraso de uma dependência autoriza dados simulados nem outro modelo de fundação. Dados sintéticos só existem em testes automatizados, nunca como substituto não declarado de dados reais em uma execução.

## Mapa

| Dependência | Dono | Prazo ou risco | Bolt que bloqueia | Se atrasar |
|---|---|---|---|---|
| Credenciais USGS (e as de EarthData, se usadas) no `.env` | A pessoa | Depende do cadastro; sem prazo conhecido | B1 | Pedir só se a validação mostrar que são necessárias; sem elas, B1 e os seguintes ficam parados; nada é simulado |
| Acesso aos pixels Landsat de nível 1 (leitura direta ou `geo-raster`) | USGS | Sem credenciais a leitura de teste falhou | B1 | Identificar os requisitos de autenticação da fonte aprovada; decidir com a pessoa antes de mudar a fonte; não declarar sucesso sem dados reais |
| API pública do OpenStreetMap (Overpass), usada por `geo-vector` | Serviço público | Falhou numa tentativa; limites de feições | B2 | Dividir mais as partes ou configurar a Overpass direta (ADR-004); preservar pedidos particionados e verificação de completude; nunca descartar feições em silêncio |
| Clay v1.5 em `geo-foundation-models` | Servidor MCP instalado | Identificador do modelo não confirmado; verificação curta em B1 e completa em B4 | B4 | B4 entrega a análise incompleta, sem fabricar (ADR-010); sem trocar de modelo sem aprovação |
| `geo-embedding-search` e uma base global de embeddings compatível | Servidor MCP instalado e quem povoar a base | Nenhuma base global foi encontrada pronta | B4 | Análise incompleta; criar ou povoar uma base global exige aprovação de escopo (ADR-007); distinguir a conectividade do MCP da disponibilidade real do modelo e da base |

## Execução parcial

A falta de dependências de similaridade nunca impede B5 de gerar saídas geoespaciais válidas. Vale o estado incompleto do ADR-010 e a categoria documentada de execução parcial. Uma análise de similaridade incompleta ou indisponível se distingue claramente de uma bem-sucedida, e não é relatada como cumprimento do requisito de embeddings do curso.
