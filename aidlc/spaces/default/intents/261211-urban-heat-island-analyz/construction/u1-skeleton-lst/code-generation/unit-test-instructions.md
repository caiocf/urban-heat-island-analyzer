# Instruções de teste — U1 `u1-skeleton-lst`

## Sources

`functional-spec.md` e `rules.md` de U1, `tech-stack-decisions.md` e `reliability-design.md` (NFR4.1 a NFR4.5), Testing Contract (`test-after`, Standard) e `code-generation-plan.md`.

## Estrutura e configuração

- Executor: `pytest`, com `hypothesis`, `pytest-cov` e a configuração em `pyproject.toml`. Testes em `tests/` (unitários e de contrato, sem rede) e `tests/integration/` (marcador `integration`, com rede e credenciais).
- Ambiente: `.venv` criado no passo 2 do plano.
- Perfis de Hypothesis: padrão com 100 exemplos por propriedade; estendido com até 1.000 por variável de ambiente `HYPOTHESIS_PROFILE=extended`.

## Comando de teste do Unit (suíte padrão, sem rede)

```bash
.venv/bin/python -m pytest tests -m "not integration" -p no:cacheprovider
```

## Cobertura

Piso de 80% de cobertura de linhas em `src/urban_heat_island`. O Build and Test confere o piso na suíte completa do projeto montado. O comando abaixo é um comando à parte, porque o limiar pode falhar com todos os testes passando:

```bash
.venv/bin/python -m pytest tests -m "not integration" --cov=urban_heat_island --cov-report=term-missing --cov-fail-under=80 -p no:cacheprovider
```

O limiar não é reduzido para passar. Uma lacuna é tratada com mais testes.

## Teste de integração com dados reais (aceitação do skeleton, NFR4.4)

```bash
.venv/bin/python -m pytest tests/integration -m integration -p no:cacheprovider
```

Exige o `.env` com as credenciais do provedor Landsat e acesso à internet. Fica fora da CI. A evidência (cena, janela lida, mecanismo de autenticação sem valores, PNG, resumo, código de saída 0, pico de memória) vai para `code-summary.md`.

## Simulação e dados de teste

- Respostas do catálogo, do MTL e do GDAL são gravadas em `tests/fixtures/` só para testes. Nenhuma fixture é usada em uma execução real.
- Relógio e `sleep` são injetados para testar esperas sem esperar.
- Rasters de teste são gerados em memória com `numpy`, determinísticos e pequenos.
- Valores-isca de credencial provam a redação em log, exceção, resumo e metadados.

## Metas

Padrão Standard: de 5 a 8 testes por módulo (`errors`, `redaction`, `resilience`, `context`, `config`, `crs`, `aoi`, `scene`, `lst`, `outputs`, `cli`, `probe` e adaptadores), com o caminho feliz e pelo menos dois casos de erro ou de borda. Propriedades de Hypothesis de U1: ida e volta de CRS e NDVI entre -1,0 e 1,0, mais o determinismo da LST.
