# Requisitos de desempenho e exatidão — U1 `u1-skeleton-lst`

## Sources

- `requirements.md`: NFR5 (tempo de execução), NFR6 (exatidão numérica) e FR9.4 (timeouts).
- `functional-spec.md` e `rules.md` de U1: BR3.1 a BR3.11, BR4.2, BR4.5, BR5.3 e BR5.4.
- `contract-summary.md`: C8 (política de timeout e tentativas) e C10 (PNG e resumo).
- Contexto: ferramenta local de usuário único, uma cena por execução, sem limite de tempo obrigatório.

## Requisitos

| ID | Requisito | Alvo mensurável | Origem |
|---|---|---|---|
| NFR5.1 | Nenhum limite de tempo obrigatório para a execução. Cada etapa e o total são medidos com relógio monotônico e gravados no log e no resumo. | Etapas `aoi`, `scene-selection`, `lst`, `write-outputs` e total presentes em 100% das execuções que chegam ao resumo; duração nunca negativa. | NFR5, BR4.5 |
| NFR5.2 | Referência informativa, sem bloquear nada: a execução do corte sobre `--bbox -105.00 39.74 -104.96 39.78` (0,04 por 0,04 grau) tem os tempos registrados para comparação futura. Nenhum teste falha por tempo. | Tempos registrados; comparação manual. | NFR5 |
| NFR5.3 | Toda chamada de rede tem tempo limite e tentativas com espera crescente e limitada, para que uma fonte lenta não trave a execução. Vale para `httpx`, para o cliente MCP e para a leitura de raster por `rasterio` e GDAL: nesta última, os tempos limite de conexão e de leitura do GDAL recebem o valor de `call_timeout_seconds`, as tentativas internas do GDAL ficam em 0, e a política do `RunContext` (tentativas, espera crescente e limitada) envolve cada leitura (NFR3.8). | Padrões de BR4.2: 60 s por chamada, 3 tentativas, espera 1 s, fator 2,0, máximo 30 s. Teste com leitura simulada que falha duas vezes e depois responde confere o número de tentativas e as esperas. | NFR5, FR9.4 |
| NFR5.4 | Objetivo de memória, não restrição de execução: o pico de memória residente da etapa `lst` é medido e registrado em `counts.peak_memory_mb` (log e `run.log`). O objetivo é ficar abaixo de 1,5 GB para a área padrão de Denver (cerca de 1.140 por 1.110 pixels, 1,3 milhão). Nenhuma execução é recusada por tamanho de área: a área de interesse segue só a validação de FR1.4. Um pico acima do objetivo gera um aviso no log, sem falha. | O pico é registrado em toda execução; a integração real com a área de Denver confere o objetivo e registra o valor medido. | NFR5 |
| NFR6.1 | Temperaturas em graus Celsius, com pelo menos uma casa decimal em toda saída e duas no resumo. A unidade (`degC` ou `°C`) é declarada no raster, no PNG e no resumo. | 100% das saídas com unidade; teste de formato. | NFR6 |
| NFR6.2 | Cálculo em precisão dupla, com armazenamento do raster em precisão simples. Estatísticas calculadas a partir dos valores em precisão dupla. Erro de arredondamento do armazenamento abaixo de 0,01 °C. | Teste compara a LST em precisão dupla com a gravada: diferença máxima abaixo de 0,01 °C. | NFR6, BR4.6 |

## Orçamento de latência por etapa (informativo)

| Etapa | Domina | Observação |
|---|---|---|
| `scene-selection` | Chamada ao catálogo STAC | Uma busca por janela, no máximo duas |
| `lst` | Download do MTL e leitura das janelas de 4 bandas | Leituras por janela, sem baixar a cena inteira |
| `write-outputs` | Renderização do PNG | Local, segundos |

Nenhum valor acima é um requisito de aceitação. Servem para detectar regressão.
