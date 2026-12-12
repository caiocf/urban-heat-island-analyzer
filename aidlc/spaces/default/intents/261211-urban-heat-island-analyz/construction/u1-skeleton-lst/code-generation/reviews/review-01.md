## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-11T06:56:34Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Minor | src/urban_heat_island/adapters/raster_gdal.py > docstring do módulo ("confirmada pela sonda"); src/urban_heat_island/config.py > comentário dos nomes das variáveis de credencial ("Confirmados pela sonda de acesso real") | Os dois textos dizem que o mecanismo Bearer e os nomes das variáveis foram confirmados pela sonda. O passo 9 está adiado e o `USGS_TOKEN` nunca existiu, então a sonda nunca rodou com credencial. O README e o `code-summary.md` dizem corretamente "Não validado". Quem ler só o código vai achar que há evidência real. | Trocar a redação por "esperado, a validar na sonda (passo 9, adiado)" e voltar a "confirmado" só depois da execução real. | New |
| R-02 | Minor | src/urban_heat_island/adapters/raster_gdal.py > `read_window` e src/urban_heat_island/adapters/http_errors.py > `tool_error_from_gdal` | Hipótese que não pude executar (sem token): no caminho do GDAL, um redirecionamento para o login do USGS provavelmente resultaria em HTML ("not recognized as a supported file format"). Isso cairia na categoria `unavailable`, que é repetível, em vez de `authentication`. A autenticação seria então repetida 3 vezes e a ação sugerida sairia errada. O `fetch_text` do MTL trata o redirecionamento ao login corretamente e roda antes, o que reduz o risco. Também não está validado que o `GDAL_HTTP_HEADERS` com o Bearer seja reenviado após um redirecionamento entre hosts. | Na execução real do passo 9, observar a mensagem do GDAL. Se for o caso, classificar a resposta HTML ou o redirecionamento ao login como `authentication` em `tool_error_from_gdal`. Cobrir com um teste de mensagem gravada. | New |
| R-03 | Minor | tests/test_cli.py > `test_real_path_does_not_load_the_synthetic_generator` | O teste usa `--bbox 1 1 0 0` (inválido), então a CLI sai com código 2 na fase de área e nunca chega a `_run_stages`. Ele prova que a importação tardia não ocorre antes da área, mas não prova que um percurso real completo, ou falho na etapa, também deixa de carregar `demo_synthetic`. É a evidência do ADR-011 de que a execução real nunca carrega o gerador. | Rodar o mesmo `subprocess` com um bbox válido e portas simuladas, por exemplo falha por credencial ausente. Depois conferir que `urban_heat_island.demo_synthetic` não está em `sys.modules`. | New |
| R-04 | Minor | src/urban_heat_island/wiring.py linhas 27-30, 38-46, 52 (85%); src/urban_heat_island/adapters/mcp_client.py linhas 51-57, 69-70 (90%) | São justamente os trechos que a execução real vai usar primeiro, a escolha MCP ou direta e a recusa de `raster = "mcp"`, e eles estão sem teste. A cobertura total de 96,24% não revela isso. Não há risco para o piso de 80%. | Acrescentar testes sem rede para `build_tools`, `build_raster` e `stac_server_name`, e para os ramos de erro do cliente MCP, antes da execução do passo 9. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| `.venv/bin/python -m pytest tests -m "not integration" -p no:cacheprovider -q` | 214 passed, 2 deselected | Suíte sem rede verde. |
| `.venv/bin/python -m pytest tests -m "not integration" --cov=urban_heat_island --cov-report=term-missing --cov-fail-under=80 -p no:cacheprovider -q` | 214 passed; cobertura total 96,24%; "Required test coverage of 80% reached" | O piso de 80% foi mantido (`fail_under = 80` no `pyproject.toml` e no CI). |
| `.venv/bin/python -m ruff check src tests` | All checks passed! | Sem problemas de lint. |
| `.venv/bin/python -m pytest tests/integration -m integration -p no:cacheprovider -q -rs` (complementar) | 2 skipped, com o motivo "USGS_TOKEN ausente ... ADIADO ... Não foi executado" | O teste de integração é relatado como pulado, nunca como aprovado. Passo 9 e passo 20 seguem sem marca no plano. |
| `aidlc engine sensor-traceability ...` | Bloqueado por regra de permissão do meu perfil. Não executado. | Verificação manual: o `code-summary.md` e o README declaram que nada foi validado contra a fonte real. Não validei o conteúdo do `traceability.json` com o sensor. |
| Verificação manual das fórmulas (`lst_kelvin`, `emissivity_from_ndvi`) | BT 300 K com emissividade 0,98 dá 301,384 K. Emissividades: NDVI -0,1 dá 0,991; 0,0 dá 0,971; 0,19 dá 0,971; 0,2 dá 0,971; 0,35 dá 0,975; 0,5 dá 0,987; 0,51 dá 0,987. | Conforme BR3.4 e BR3.5, com lambda = 10,895e-6 m e rho = 1,438e-2 m·K. |

### Summary

O código implementa as regras BR1 a BR5.9 e o ADR-011 como foi aprovado. Os dados sintéticos só entram por `--demo-synthetic`, sempre rotulados, e o modo real os recusa na `LstCalculator` e no `OutputWriter`. Nenhuma credencial é lida no modo de demonstração, o TLS não é desligado e o `rasterio.Env` tem escopo de bloco. O risco que resta é que o acesso real (Bearer, GDAL, MTL) nunca foi exercitado. O `code-summary.md` e o README dizem isso com clareza, mas dois comentários no código dizem o contrário.
