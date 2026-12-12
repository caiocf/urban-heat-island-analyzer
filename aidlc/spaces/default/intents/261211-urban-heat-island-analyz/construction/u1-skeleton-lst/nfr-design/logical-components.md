# Componentes lógicos — U1 `u1-skeleton-lst`

## Sources

- `performance-requirements.md`, `security-requirements.md`, `scalability-requirements.md`, `reliability-requirements.md`, `observability-requirements.md` e `tech-stack-decisions.md` de U1 (NFR1 a NFR8).
- `functional-spec.md` de U1 (fluxos F1 a F5, BR1.x a BR5.x) e `contract-summary.md` (C8 `RunContext` e portas, C9 CLI, C10 saídas, C11 MCP).
- `decisions.md`: ADR-002 (PipelineCli orquestra, etapas só dependem do `RunContext`), ADR-003, ADR-005, ADR-008, ADR-009.
- Este documento reutiliza as decisões aprovadas e só nomeia os módulos que as realizam. Nenhuma abstração nova além das portas já aprovadas em C8.

## Estrutura do pacote (um pacote, um processo)

```text
src/urban_heat_island/
  cli.py          PipelineCli: argumentos, ordem das etapas, ExecutionOutcome, código de saída
  config.py       carrega padrões, TOML e CLI (precedência BR1.2, D9); lê o .env para o RunContext
  context.py      RunContext, RunRecord, step(), record_provenance(), dependency_status()
  redaction.py    SensitiveValue, SensitiveUrl, sanitize_url, redact_mapping, redact_text, filtro de log
  resilience.py   call_with_policy: timeout, tentativas com espera crescente, mapeamento de erros
  errors.py       PipelineStageError, ToolError, categorias
  ports.py        ToolPort e RasterReaderPort (protocolos), com as implementações escolhidas por config
  adapters/       mcp_client.py (SDK mcp), stac_direct.py (httpx), raster_gdal.py (rasterio, fetch_text via httpx)
  crs.py          conversões WGS84 e projetado (bbox, pontos, geometrias); dono: U1 (D4)
  aoi.py          AreaOfInterest
  scene.py        LandsatSceneSelector
  lst.py          LstCalculator: MTL, sonda de acesso real, janela, máscara, fórmulas, raster local
  outputs.py      OutputWriter: PNG, resumo, escrita atômica, remoção do PNG antigo, .gitignore da saída
tests/            unitários e de contrato (sem rede) e tests/integration (marcador integration)
```

`cli.py` é o único módulo que importa todas as etapas. As etapas importam só `context`, `errors`, `redaction`, `crs` e os tipos de entidade. `outputs.py` nunca decide o código de saída.

## Componentes lógicos e domínios de falha

| Componente | Responsabilidade de NFR | Falha | Alcance da falha |
|---|---|---|---|
| `redaction` | NFR3.1, NFR3.3, NFR3.8(d), NFR7 | Bug deixaria vazar segredo | Toda saída. Por isso é o primeiro módulo testado e tem teste de isca. |
| `resilience` | NFR5.3, NFR5.5, NFR3.8(b) | Tentativas demais ou de menos | Todas as chamadas de rede |
| `adapters/raster_gdal` | NFR3.4, NFR3.8, NFR5.3 | Falha de rede ou de autenticação | Etapa `lst` |
| `adapters/mcp_client`, `stac_direct` | NFR3.4, NFR5.3 | Servidor ou catálogo fora do ar | Etapa `scene-selection` |
| `context` | NFR2.1, NFR7.2, NFR7.3, NFR7.4, NFR5.4 | Registro incompleto | Resumo e log da execução |
| `outputs` | NFR1.2, NFR1.3, NFR8.1, NFR6.1 | Disco cheio, sem permissão | Só a gravação; arquivo anterior bom preservado |
| `lst` | NFR1.1, NFR6.2 | Dado inválido | Resultado da execução, sem efeito em outras |

Cada execução é um processo independente, sem estado compartilhado entre execuções. O raio de uma falha é uma execução. A única área compartilhada entre execuções é a pasta de saída (NFR1.2, NFR1.3).

## Recursos compartilhados

| Recurso | Dono | Regra |
|---|---|---|
| Pasta de saída e `work/<run_id>/` | `outputs.py` | Escrita atômica; `.gitignore` interno com `*` (NFR8.1) |
| Variáveis do `.env` | `config.py` e `context.py` | Só o `RunContext` lê; valores viram `SensitiveValue` |
| Configuração do GDAL | `adapters/raster_gdal.py` | Aplicada em escopo de bloco, nunca no ambiente do processo (NFR3.8) |
