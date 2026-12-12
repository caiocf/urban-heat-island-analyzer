# Design de confiabilidade — U1 `u1-skeleton-lst`

## Sources

- `reliability-requirements.md` de U1 (NFR1.1 a NFR1.3, NFR2.1, NFR2.2, NFR5.5) e `performance-requirements.md` (NFR5.3).
- `security-requirements.md` (NFR3.8) e `scalability-requirements.md` (NFR8.1).
- `functional-spec.md` (BR4.2, BR4.6, BR4.8, BR4.10, BR5.5, BR5.6, BR5.8) e `contract-summary.md` (C8 erros e tentativas, C9 códigos).
- `nfr-design-guide.md` (padrões de resiliência) e `nfr-design-patterns.md`, usados só onde o contexto os justifica.

## Padrões escolhidos e descartados

| Padrão | Decisão | Motivo |
|---|---|---|
| Timeout em toda chamada | Adotado | NFR5.3 |
| Tentativas com espera crescente e limitada | Adotado | NFR5.5, FR9.4 |
| Jitter na espera | Não | Execução única de um usuário, sem cliente concorrente; a espera é determinística e testável |
| Circuit breaker, bulkhead, limitador de taxa | Não | Processo sequencial, uma cena, poucas chamadas; sem ganho |
| Fallback automático de fonte | Não | NFR2.2: alternativa direta só por configuração explícita |
| Escrita atômica | Adotado | NFR1.2 |

## `call_with_policy` (módulo `resilience`)

```text
def call_with_policy(op, policy, name):          # op: leitura sem efeito colateral
    for n in 1..policy.max_attempts:
        try: return op(timeout=policy.call_timeout)
        except ToolError as e:
            if e.category in {authentication, validation} or n == max: raise → PipelineStageError(stage)
            sleep(min(initial * factor**(n-1), max_delay))
```

**Leituras do `rasterio` e GDAL.** O GDAL não devolve código HTTP: o erro chega como `RasterioIOError` com texto livre (um 403 pode aparecer como formato não suportado). Por isso: (1) a sonda de acesso real valida o acesso com uma requisição `httpx` ao ativo (`HEAD` ou `GET` de bytes iniciais), que dá o código HTTP real, e classifica 401, 403, 404, 429 e 5xx pelo mapeamento abaixo; (2) na leitura pelo `rasterio`, o adaptador extrai o código HTTP da mensagem quando existir (por exemplo, `HTTP response code: 503`), e sem código a categoria padrão é `network` (repetível, dentro do limite de tentativas); (3) entre tentativas, o adaptador limpa o cache HTTP do GDAL e os identificadores de arquivo abertos (`VSICurlClearCache`), para que uma falha antiga não seja devolvida de novo; (4) o texto bruto do GDAL só vai para `PipelineStageError.detail` depois de `redact_text`. A sonda confirma na prática o texto real dos erros, e a tabela de extração fica em constantes testadas com mensagens gravadas.

Mapeamento de erros para categorias de `ToolError`: tempo esgotado ou conexão recusada para `network`; HTTP 429, 500, 502, 503 e 504 para `upstream` (repetíveis); HTTP 401 e 403 e credencial ausente para `authentication` (não repetível); resposta que não é raster ou JSON válido para `unavailable`; HTTP 400 e 404 de recurso inexistente para `validation`. O `sleep` e o relógio são injetáveis, para os testes não esperarem.

## Escrita atômica e arquivos antigos (NFR1.2, NFR1.3)

1. `write_atomic(path, bytes)`: cria o temporário no mesmo diretório, escreve, `fsync`, `os.replace`; em exceção, remove o temporário e propaga.
2. Depois que a área é validada, o `PipelineCli` pede ao `OutputWriter` o conjunto de arquivos da execução. Se a execução não produzirá o PNG (sem pixel válido ou falha), `outputs` remove o `lst_temperature.png` existente antes de gravar o resumo. O PNG gravado leva o `run_id` na legenda e nos metadados.
3. O resumo lista em `files` só o que a execução gerou.

## Reprodutibilidade (NFR1.1)

Cálculo em `float64`, na mesma ordem, sem threads nem aleatoriedade, e estatísticas por `numpy` sobre a mesma máscara. O raster é gravado em `float32` com a mesma grade. O teste executa o cálculo duas vezes e compara os bytes do raster e as estatísticas. `run_id` e tempos são os únicos campos que variam.

## Falhas e códigos

Os modos de falha e os códigos de saída seguem a tabela de `reliability-requirements.md`. A decisão do desfecho é só do `PipelineCli` (BR5.1), por precedência. Exceções não previstas viram `PipelineStageError(category=internal)` com a etapa nomeada, sem rastreio de pilha com segredo, e o código 1.
