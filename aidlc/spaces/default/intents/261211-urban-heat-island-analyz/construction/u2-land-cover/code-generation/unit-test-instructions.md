# Instruções de teste — U2 `u2-land-cover`

## Sources

`functional-spec.md` e `rules.md` de U2, `code-generation-plan.md` de U2 e as instruções de U1 (ferramentas e piso de cobertura).

## Estrutura

Mesmo executor de U1 (`pytest`, `hypothesis`, `pytest-cov`, `.venv`). Respostas do OpenStreetMap gravadas em `tests/fixtures/osm/` só para testes.

## Comando de teste do Unit (sem rede)

```bash
.venv/bin/python -m pytest tests/test_land_cover.py tests/test_vector_adapters.py -m "not integration" -p no:cacheprovider
```

## Cobertura

O piso de 80% de linhas em `src/urban_heat_island` vale para o projeto inteiro e é conferido pelo comando de verificação aprovado na suíte completa:

```bash
.venv/bin/python -m pytest tests -m "not integration" --cov=urban_heat_island --cov-fail-under=80 -p no:cacheprovider -q
```

## Teste de integração real (adiado, ADR-011)

```bash
.venv/bin/python -m pytest tests/integration/test_real_osm.py -m integration -p no:cacheprovider
```

Sem a variável de opt-in `UHI_RUN_REAL_OSM=1` aparece como `skipped`; não conta como aprovado.

## Metas

De 5 a 8 testes por módulo (porta e adaptadores, `LandCoverProvider`, modo sintético), com caminho feliz e casos de erro e borda; uma propriedade Hypothesis de reprojeção de geometria.
