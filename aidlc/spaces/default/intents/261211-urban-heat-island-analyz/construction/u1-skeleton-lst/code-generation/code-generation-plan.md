# Plano de geração de código — U1 `u1-skeleton-lst`

## Summary

- Builds: pacote Python `urban_heat_island` e a CLI `uhi-analyzer` do primeiro corte: área, cena Landsat real, LST, PNG e resumo de execução.
- Touches: `pyproject.toml`, `src/urban_heat_island/`, `tests/`, `.env.example`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `README.md` e linhas novas em `.gitignore`.
- Tests: cerca de 80 testes (unitários e de contrato, sem rede, com propriedades Hypothesis) mais 1 teste de integração com dados reais do Landsat, fora da suíte padrão.

## Sources

`functional-spec.md`, `rules.md` e `entities.md` de U1 (BR1.x a BR5.x), `nfr-requirements/` e `nfr-design/` de U1 (NFR1 a NFR8, módulos de `logical-components.md`), `contract-summary.md` (C8 a C11), `unit-of-work.md` (U1) e `requirements.md` (FR1 a FR3, FR9). Metodologia de testes: test-after, por camada (Testing Contract: `test-after`, estratégia Standard, piso de 80% de cobertura de linhas em `src/`).

## Regras de execução desta geração

- **Mudança aprovada pela pessoa (2026-12-11):** a validação real da autenticação do USGS e do acesso aos dados reais (passo 9 e o teste de integração do passo 20) fica **adiada** até a etapa final de testes de integração. A geração continua a partir do passo 10, com mocks, fixtures e dados sintéticos só em teste, e com um modo de demonstração sintética local identificado de forma explícita (passo 23). Dado sintético nunca é apresentado como observação real de satélite, e um teste de integração adiado não é marcado como aprovado. As integrações reais (Landsat, OpenStreetMap, MCP, Clay v1.5) continuam implementadas e configuráveis. A sonda continua implementada e testada sem rede; só a execução dela contra a fonte real foi adiada.
- Nenhum dado, resposta ou resultado é inventado. Fixtures de teste são só de teste e nunca entram em uma execução real.
- Nenhuma operação de nuvem paga é executada. O acesso a dados é só a APIs públicas e ao USGS com as suas credenciais. Um bucket com cobrança por requisitante (por exemplo, `usgs-landsat` na AWS) não é usado sem a sua aprovação.
- O ambiente virtual é `.venv`, criado e instalado só pelos comandos nomeados no passo 2. Se uma biblioteca não tiver pacote para o Python 3.15.2 desta máquina, a geração para e pergunta antes de instalar outra versão do Python.
- Os arquivos que já estavam no projeto (`.gitignore`, `AGENTS.md`) permanecem como estão, exceto a alteração nomeada no passo 1.

## Passos

- [x] **Passo 1: Estrutura e configuração de produção.** Criar `pyproject.toml` (pacote, `requires-python`, comando `uhi-analyzer`, dependências de execução e de desenvolvimento, configuração de Black, Ruff, pytest e cobertura com `fail_under = 80` sobre `urban_heat_island`), `src/urban_heat_island/__init__.py`, `.env.example` (só nomes de variáveis), e acrescentar ao `.gitignore` existente as linhas `output/`, `work/`, `*.tif`, `*.tiff`, `.env`, `.env.*`, `!.env.example`, `.venv/`, `.coverage`, `__pycache__/`, `.hypothesis/`, `.pytest_cache/` (alteração necessária para NFR8.1 e NFR3.2). Rastreia: BR4.9, NFR3.2, NFR8.1, NFR4.2.
- [x] **Passo 2: Executor de testes e ambiente.** Criar o ambiente com `python3 -m venv .venv` e instalar com `.venv/bin/python -m pip install -e ".[dev]"`. Fixar as versões depois da instalação com `.venv/bin/python -m piptools compile --generate-hashes` gerando `requirements.lock` (NFR4.5). Criar `tests/conftest.py` (perfil Hypothesis padrão de 100 exemplos e estendido de 1.000 por variável de ambiente, marcador `integration`, relógio e `sleep` injetáveis). Gravar o comando exato de teste em `unit-test-instructions.md`. Rastreia: NFR4.1, NFR4.3, NFR4.5.
- [x] **Passo 3: `errors` e `redaction`: implementar.** `PipelineStageError`, `ToolError`, `SensitiveValue`, `SensitiveUrl`, `sanitize_url`, `redact_mapping`, `redact_text` com registro de valores conhecidos, e o filtro do `logging`. Rastreia: BR4.3, NFR3.1, NFR3.3.
- [x] **Passo 4: `errors` e `redaction`: escrever e rodar os testes.** Valor-isca em `repr`, `str`, formatação, exceção, log e metadados; URL assinada, cabeçalho `Authorization` e token em texto livre.
- [x] **Passo 5: `resilience`, `context` e `config`: implementar.** `call_with_policy` (categorias repetíveis e não repetíveis, espera crescente e limitada, relógio e `sleep` injetáveis), `RunContext` e `RunRecord` (`run_id`, `step()`, procedência, `DependencyStatus`, pico de memória), carga de padrões, TOML e CLI, leitura do `.env`, verificações de inicialização (TLS e depuração do GDAL). Rastreia: BR4.1, BR4.2, BR4.5, BR4.7, NFR3.4, NFR3.8, NFR5.1, NFR5.3, NFR5.5, NFR7.1 a NFR7.4.
- [x] **Passo 6: `resilience`, `context` e `config`: escrever e rodar os testes.** Tentativas, esperas e categorias; duração monotônica; precedência CLI, TOML, padrão; segredo recusado no TOML; `GDAL_HTTP_UNSAFESSL` recusada.
- [x] **Passo 7: Sonda de acesso real: implementar.** Módulo `probe` (executável por `python -m urban_heat_island.probe`) que usa `config`, `context` e os adaptadores: busca STAC de uma cena da área do corte, confirma as chaves reais dos ativos e o nome da propriedade de nuvens, baixa o MTL com as credenciais, valida os coeficientes e lê uma janela de 16 por 16 pixels da banda 10 (BR3.12), classificando os erros do GDAL (BR3.12, NFR3.8, `reliability-design.md`). Inclui os adaptadores `stac_direct` (`httpx`), `mcp_client` (SDK `mcp`) e `raster_gdal` (`rasterio.Env` em escopo de bloco). Rastreia: BR2.7, BR3.12, BR4.4, BR4.8, NFR3.8.
- [x] **Passo 8: Sonda de acesso real: testes sem rede.** Respostas gravadas do catálogo, mensagens do GDAL gravadas para a extração do código HTTP, categorias de erro, credencial ausente, MTL sem coeficiente.
- ⏸ **[ADIADO, NÃO CONCLUÍDO] Passo 9 (aprovado pela pessoa; sem caixa de seleção para o engine não o contar como pendente do build; a validação segue pendente até a etapa final de integração): Executar a sonda de acesso real (ponto de decisão).** Adiado para a etapa final de testes de integração, quando houver o `USGS_TOKEN` no `.env`. Evidência já obtida sem credencial: a busca STAC escolheu a cena `LC09_L1TP_034032_20261202_20261202_02_T1` e o download sem token responde 302 para o login do USGS. Não validado: MTL, janela de 16 por 16 pixels, mecanismo de autenticação e erros reais do GDAL. Texto original do passo: Rodar `.venv/bin/python -m urban_heat_island.probe` com as credenciais do `.env`. Se funcionar, registrar a evidência (cena, chaves dos ativos, mecanismo de autenticação sem valores, tamanho da janela lida) em `code-summary.md` e seguir. Se falhar por credencial, autenticação ou acesso, parar, sem inventar dados, e dar a você instruções acionáveis (variáveis do `.env` a preencher, onde obter a credencial, o erro sanitizado). Rastreia: BR3.12, NFR4.4.
- [x] **Passo 10: `crs` e `aoi`: implementar.** Módulo único de conversão de coordenadas (bbox, pontos, geometrias, WGS84 e projetado), `AreaDefinition` com validação (BR1.1 a BR1.4), `area_id` determinístico. Rastreia: BR1.1 a BR1.4, BR3.7, D4.
- [x] **Passo 11: `crs` e `aoi`: escrever e rodar os testes.** Rejeições de BR1.3 por campo, Denver padrão, bbox e GeoJSON, antimeridiano; propriedade Hypothesis 2 (ida e volta de CRS, EPSG:4326 para UTM e de volta, tolerância de 1e-8 grau, ordem de eixos).
- [x] **Passo 12: `scene`: implementar.** `LandsatSceneSelector`: data de referência, janelas de 16 e 30 dias, elegibilidade, ordem determinística, fallback, erro sem cena, validação dos metadados do catálogo, `SceneSelection` (BR2.1 a BR2.8). Rastreia: BR2.1 a BR2.8.
- [x] **Passo 13: `scene`: escrever e rodar os testes.** Catálogo simulado só em teste: janelas, elegibilidade, empates, fallback, nenhuma cena, ativo ausente.
- [x] **Passo 14: `lst`: implementar.** Leitura do MTL, janela de pixels (BR3.1), máscara com `mask_summary` (BR3.6), radiância e temperatura de brilho, NDVI com refletância negativa levada a 0, emissividade, mono-window com lambda em metros, estatísticas, raster local atômico, procedência, medição de memória, produto não DN recusado (BR3.1 a BR3.11, BR3.13). Rastreia: BR3.1 a BR3.11, BR3.13, BR4.6.
- [x] **Passo 15: `lst`: escrever e rodar os testes.** Fixtures determinísticas de DN e coeficientes; valor de referência (BT de 300 K e emissividade 0,98 dão cerca de 301,4 K); máscara por motivo e soma de `mask_summary`; refletância negativa; NDVI com soma zero; água, solo e vegetação; saturação; zero pixels válidos; determinismo; propriedade Hypothesis 3 (NDVI entre -1,0 e 1,0).
- [x] **Passo 16: `outputs`: implementar.** `write_atomic`, PNG (1200 por 900, legenda `LST (°C)`, `run_id`), `run_summary.md` com os campos de BR5.4 e a nota de método, remoção do PNG antigo, `.gitignore` interno da pasta de saída, `WriteResult`. Rastreia: BR4.10, BR5.3 a BR5.6, BR5.8, NFR1.2, NFR1.3, NFR6.1.
- [x] **Passo 17: `outputs`: escrever e rodar os testes.** Escrita atômica com falha injetada, PNG antigo removido sem pixel válido, campos do resumo, `.gitignore` interno, `git check-ignore` em saída personalizada.
- [x] **Passo 18: `cli`: implementar.** `PipelineCli` (opções de D1, ordem das etapas, `ExecutionOutcome` por precedência, códigos 0, 1 e 2, log em arquivo só depois da área validada, `--help` com os códigos) e o ponto de entrada `uhi-analyzer`. Rastreia: BR5.1, BR5.2, BR5.7, BR4.8.
- [x] **Passo 19: `cli`: escrever e rodar os testes.** Códigos de saída, precedência do desfecho, uso inválido sem arquivos, falha de etapa com resumo, fluxo completo com portas simuladas.
- ⏸ **[TESTE ESCRITO, EXECUÇÃO ADIADA, NÃO APROVADO] Passo 20 (aprovado pela pessoa; escrito, aparece como skipped sem credencial, execução real pendente até a etapa final): Teste de integração real.** O teste é escrito e marcado `integration`; sem credencial ele aparece como `skipped` com o motivo, nunca como aprovado. A execução real fica para a etapa final. `tests/integration/test_real_landsat.py` (marcador `integration`): a sonda e o corte completo sobre `--bbox -105.00 39.74 -104.96 39.78`, com PNG e resumo válidos, código 0 e pico de memória registrado. Rodar localmente e guardar a evidência. Rastreia: NFR4.4, NFR5.4.
- [x] **Passo 21: CI e pre-commit.** `.pre-commit-config.yaml` (Black, Ruff, `detect-secrets`, `check-added-large-files`) e `.github/workflows/ci.yml` (Black, Ruff, testes com `--cov-fail-under=80`, `pip-audit` como aviso). Rastreia: NFR3.2, NFR3.6, NFR4.1, NFR4.2.
- [x] **Passo 22: Documentação e rastreabilidade.** `README.md` (instalação, `.env`, uso, códigos de saída, formato dos arquivos, lista das dependências externas ainda não validadas e instruções para rodar com dados reais depois, e o aviso do modo de demonstração sintética), `code-summary.md`, `source-manifest.json` e `traceability.json`.
- [x] **Passo 23 (novo, aprovado pela pessoa): Modo de demonstração sintética local.** Opção `--demo-synthetic` da CLI que gera uma cena e rasters sintéticos determinísticos em memória (sem rede e sem credencial) e roda o mesmo cálculo e as mesmas saídas. Toda saída traz o rótulo `SINTÉTICO, NÃO É OBSERVAÇÃO DE SATÉLITE`: no título e rodapé do PNG, em `data_origin: synthetic` no resumo, no `scene_id` `SYNTHETIC-DEMO` e na procedência. A execução em modo real nunca usa dados sintéticos, e o modo sintético nunca é o padrão nem é ativado por fallback. Testes: rótulos presentes em todas as saídas, modo real recusa dados sintéticos, nenhuma credencial lida no modo sintético. Rastreia: ADR-011, FR9.6 (ajustado).
- [x] **Passo 24 (novo, aprovado pela pessoa): `tasks.md` consolidado.** Gerar `aidlc/spaces/default/intents/261211-urban-heat-island-analyz/tasks.md` com as tarefas T1 a T10 do curso mapeadas aos Units, o estado de cada uma (nada marcado como concluído sem implementação e validação reais) e as validações externas adiadas.

## Assumptions

Nenhum elemento de modelo de dados novo além dos de `entities.md`. Duas escolhas técnicas da geração, sujeitas ao resultado da sonda: o mecanismo de autenticação do provedor Landsat e os nomes das variáveis do `.env` (OQ1).

## Testing Contract

```json
{
  "version": 1,
  "methodology": "test-after",
  "source": "team",
  "ordering": "implement each component layer, then write and run that layer's tests.",
  "scope": "classic",
  "test_strategy": "standard",
  "project_type": "greenfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    },
    {
      "layer": "team",
      "text": "Adotamos a abordagem **test-after** como padrão para este projeto de ciência de dados\ngeoespacial: o código de produção é implementado primeiro; os testes são escritos e\nexecutados em seguida.\n\n- **Methodology**: test-after\n- **Methodology evidence**: Team chose test-after for this data-science pipeline; external APIs (NASA EarthData) and large raster datasets make writing failing tests before stable pipeline code costly.\n- **Ordering**: implement each component layer, then write and run that layer's tests.\n- **Cobertura mínima**: piso de 80% de cobertura de linhas no código de lógica de\n  negócio (módulos em `src/`); o pipeline de CI falha se a cobertura regredir abaixo\n  desse piso. Código de exploração em notebooks não está sujeito ao piso obrigatório.\n- **Ferramentas**: pytest como executor de testes; coverage.py para medição de cobertura\n  de linhas; relatório integrado ao GitHub Actions.\n- **Tipos de teste**:\n  - Unitários: funções de cálculo de LST, transformações de índice H3, lógica de\n    clustering com dados de entrada fixos (fixtures determinísticas).\n  - De integração: chamadas reais à API Landsat/USGS sobre um conjunto de dados pequeno\n    e estável (fixture geográfica de bounding box reduzido).\n- **Execução em CI**: a suite completa roda a cada push para `main`.\n\n---"
    }
  ],
  "obligations": {
    "strategy": "standard",
    "strategy_volume": [
      "Five to eight tests per component.",
      "Unit tests plus integration tests for key boundaries.",
      "Add E2E, performance, or security tests when requirements demand them."
    ],
    "scope_floor": [
      "Keep the existing test suite green.",
      "This scope adds no extra new-test floor beyond the selected test strategy."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "test-after",
    "runner_step": "Bootstrap the minimal test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Bootstrap the minimal test runner/configuration and record the exact unit-scoped command.",
      "Data model / database behavior - implement.",
      "Data model / database behavior - write and run its tests after implementation.",
      "Repository / data access - implement.",
      "Repository / data access - write and run its tests after implementation.",
      "Business logic - implement.",
      "Business logic - write and run its tests after implementation.",
      "API / endpoint - implement.",
      "API / endpoint - write and run its tests after implementation.",
      "Frontend behavior - implement.",
      "Frontend behavior - write and run its tests after implementation.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:ee41c692860b4c9be98a1d791eb916726f739079be9e89b973b4cc6d77d12721",
  "contract_sha256": "sha256:848ea0e0df4e7caa8a6014fdfd7d4f057128829213fc8da07ba98615b78ccdef"
}
```
