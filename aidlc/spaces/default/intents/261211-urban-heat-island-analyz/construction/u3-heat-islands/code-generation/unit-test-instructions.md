# Instruções de teste — U3 `u3-heat-islands`

## Sources

`functional-spec.md` e `rules.md` de U3, `code-generation-plan.md` de U3 e as instruções de U1 (ferramentas e piso de cobertura).

## Estrutura

Mesmo executor de U1 (`pytest`, `hypothesis`, `pytest-cov`, `.venv`). Rasters de teste pequenos gerados em `tmp_path` pelos próprios testes; polígonos construídos no código do teste. Nenhuma rede.

## Comando de teste do Unit (sem rede)

```bash
.venv/bin/python -m pytest tests/test_heat_islands.py tests/test_heat_islands_properties.py -m "not integration" -p no:cacheprovider
```

## Cobertura

O piso de 80% de linhas em `src/urban_heat_island` vale para o projeto inteiro e é conferido pelo comando de verificação aprovado na suíte completa:

```bash
.venv/bin/python -m pytest tests -m "not integration" --cov=urban_heat_island --cov-fail-under=80 -p no:cacheprovider -q
```

## Metas

De 5 a 8 testes por camada (agregação e limiar, cobertura por célula, ilhas e ranking, ligação), com caminho feliz e casos de erro e borda; propriedades Hypothesis 1 e 4. U3 não tem teste de integração real: é cálculo local (ADR-009).
