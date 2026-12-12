# Especificação funcional — U4 `u4-similarity`

## Sources

- `unit-of-work.md` (U4), `stories.md` (US7.1: AC7.1.1 a AC7.1.5), `requirements.md` (FR7.1 a FR7.10, FR9.6), `components.md` (`SimilaritySearch`) e `contract-summary.md` (C4, C6, C11).
- `decisions.md` (ADR-007, ADR-010, ADR-011), `entities.md` e `rules.md` desta pasta, e os esquemas de `embed_tile` e `search_embeddings` vistos nesta sessão sem chamada.

## Escopo

U4 implementa `SimilaritySearch.search(islands, scene, context) -> SimilarityResult` (C4). Usa `geo-foundation-models` (`embed_tile`) e `geo-embedding-search` (`search_embeddings`) pela porta de ferramentas de U1, com timeout e tentativas de U1. Não grava arquivos (U5). A validação real do Clay v1.5, do servidor de busca e da base global fica para a integração final (ADR-011); os testes automatizados usam respostas gravadas.

## Fluxo

1. Aplicabilidade e seleção das ilhas (BR8.1).
2. Validação do modelo (BR8.2).
3. Para cada ilha em ordem de rank: tile (BR8.3) e embedding (BR8.4).
4. Validação da base (BR8.5), uma vez.
5. Busca das 3 melhores por ilha (BR8.6).
6. Estado final e classificação da falha (BR8.7), procedência (BR8.9).

A primeira falha de dependência interrompe os passos seguintes que dependem dela; embeddings já obtidos ficam no resultado, e as ilhas sem busca ficam `incomplete`.

## Estados

| status | Condição | failed_dependency |
|---|---|---|
| `not_applicable` | nenhuma ilha | `None` |
| `complete` | cinco verificações aprovadas, base global verificada e todas as ilhas concluídas | `None` |
| `incomplete` | qualquer falha de dependência ou de ilha, ou modo sintético | a primeira na ordem de BR8.7 (ou `global_embedding_database` no modo sintético) |

## Pontos ainda não validados (ADR-011)

- O esquema de `embed_tile` diz que, sem `data`, o embedding vem só dos atributos estruturais do tile. U4 sempre envia `data` e exige que a resposta declare o Clay v1.5. Uma resposta que não o declare falha `model_version`.
- `search_embeddings` não informa escopo, métrica, período nem dimensão da base. Por isso a base é declarada em `[similarity.database]`, e sem declaração a busca nunca é tratada como global.
- As bandas e o tamanho do tile aceitos pelo Clay v1.5 neste servidor são hipótese configurável até a validação real.

## Testes

Unitários sem rede com uma porta de ferramentas falsa e respostas gravadas em `tests/fixtures/similarity/`: nenhuma ilha, menos de 5 ilhas, 5 ou mais ilhas; cada uma das quatro falhas na ordem; modelo sem declaração de Clay v1.5; sensor não declarado; dimensão divergente; vetor com valor não finito; tile com poucos pixels válidos; base sem declaração, regional, fora do período e vazia; menos de 3 correspondências; resultado sem localização; determinismo; nenhuma chamada a `lookup_embeddings`; modo sintético rotulado e `incomplete`; porta sintética recusada na execução real. Um teste de integração real marcado `integration`, pulado sem `UHI_RUN_REAL_SIMILARITY=1` e nunca contado como aprovado.

## Assumptions & Open Questions

- [assumption] O servidor `geo-foundation-models` declara modelo, versão e sensor aceito na resposta de `embed_tile` ou num registro consultável; isso será confirmado na integração final (OQ2).
- [assumption] Os metadados de cada resultado de `search_embeddings` trazem longitude e latitude; sem elas o resultado é descartado e contado.
