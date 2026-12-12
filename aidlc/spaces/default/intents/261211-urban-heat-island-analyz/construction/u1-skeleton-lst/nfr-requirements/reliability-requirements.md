# Requisitos de confiabilidade — U1 `u1-skeleton-lst`

## Sources

- `requirements.md`: NFR1 (reprodutibilidade), NFR2 (procedência), FR9.3 (escrita atômica), FR9.4 (timeouts e tentativas) e FR9.6 (sem dados simulados).
- `rules.md` e `functional-spec.md` de U1: BR4.2, BR4.6, BR4.7, BR4.8, BR4.10, BR5.1 a BR5.8.
- `contract-summary.md`: C8 (política de tentativas e erros), C9 (códigos de saída) e C10 (falha atômica).
- `decisions.md`: ADR-003, ADR-008 e ADR-010.

## Requisitos

| ID | Requisito | Verificação |
|---|---|---|
| NFR1.1 | Para a mesma cena e os mesmos parâmetros, a LST, as estatísticas e `mask_summary` são idênticos entre execuções. Só `run_id` e os tempos variam. | Teste executa o cálculo duas vezes sobre uma fixture e compara os valores byte a byte; teste Hypothesis de determinismo. |
| NFR1.2 | Nenhum arquivo parcial: toda escrita é feita em arquivo temporário no mesmo diretório e renomeada. Em falha, o temporário é removido e o arquivo bom anterior permanece. | Teste injeta falha no meio da escrita e confere que não sobra arquivo parcial nem se perde o anterior. |
| NFR1.3 | Um PNG de uma execução anterior nunca é lido como resultado de uma execução que falhou. Depois que a área é validada, toda execução que não produz o PNG (sem pixel válido ou falha de etapa) remove o `lst_temperature.png` existente na pasta de saída, de forma atômica, antes de gravar o resumo. O PNG gravado traz o `run_id` na legenda e nos metadados, e o resumo lista como `files` só o que a execução gerou. | Teste: executar com sucesso, depois executar sem pixel válido na mesma pasta; o PNG não existe, o resumo lista só o resumo e o log. Teste confere o `run_id` no PNG. |
| NFR2.1 | Toda fonte externa e todo cálculo local tem uma `ProvenanceEntry` sanitizada: catálogo, ativos Landsat, MTL, configuração e cálculo da LST. | Teste confere as entradas esperadas em uma execução simulada. |
| NFR2.2 | Nunca há dados simulados nem substituição silenciosa de fonte. Dependência indisponível gera falha nomeando a dependência, e a alternativa direta só vale por configuração explícita, registrada no resumo. | Teste de cada falha de dependência confere a mensagem, o código 1 e a ausência de saída com dados inventados. |
| NFR5.5 | Falhas transitórias (rede, indisponível, upstream) são repetidas com espera crescente e limitada. Falhas de validação e de autenticação não são repetidas. Todas as chamadas de U1 só leem dados, então nenhuma tentativa repete efeito colateral. | Testes da política com relógio simulado: número de tentativas, esperas e categorias não repetidas. |

## Modos de falha

| Componente | Falha | Comportamento | Código |
|---|---|---|---|
| Catálogo STAC | Fora do ar, lento, resposta inesperada | Timeout, tentativas, depois `source_unavailable` nomeando `scene-selection` | 1 |
| Catálogo STAC | Nenhuma cena elegível | `data_unavailable` com área, janelas e limite, distinto de rede | 1 |
| Ativos Landsat | Credencial ausente ou recusada | `authentication`, sem tentativas, com a ação sugerida | 1 |
| Ativos Landsat | Arquivo que não é raster válido | `source_unavailable` com a ação sugerida | 1 |
| MTL | Coeficiente ausente ou não numérico | `data_unavailable` nomeando o campo | 1 |
| Cálculo | Nenhum pixel válido | Resumo com estatísticas indisponíveis, sem PNG | 1 |
| Saída | Diretório sem permissão, disco cheio ou somente leitura | Falha nomeando o caminho; arquivo anterior preservado | 1 |
| CLI | Uso ou área inválidos | Mensagem em stderr, nada gravado | 2 |

## Disponibilidade e recuperação

Não há SLA de disponibilidade: é uma ferramenta local executada sob demanda. A recuperação é repetir a execução, que é segura, porque cada execução grava de forma atômica e não altera estado externo. Não há backup, replicação nem recuperação de desastre a especificar. Degradação parcial (execução parcial por falha de embeddings) pertence a U4 e U5.
