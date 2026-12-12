# Design de segurança — U1 `u1-skeleton-lst`

## Sources

- `security-requirements.md` de U1 (NFR3.1 a NFR3.8), `scalability-requirements.md` (NFR8.1) e `tech-stack-decisions.md` (NFR3.6, NFR4.5).
- `performance-requirements.md` (NFR5.3) e `reliability-requirements.md` (NFR2.2) para tempos limite, tentativas e falha sem dados simulados.
- `functional-spec.md` (BR1.3, BR3.12, BR4.3, BR4.4) e `contract-summary.md` (C8 `RedactionPolicy`).
- `decisions.md`: ADR-003 e ADR-008.

## Defesa em camadas

| Camada | Mecanismo | Requisitos |
|---|---|---|
| Origem | Credenciais só em variáveis de ambiente lidas do `.env` pelo `RunContext`, embrulhadas em `SensitiveValue` na leitura. `config.py` rejeita chave de segredo no TOML ou na CLI. | NFR3.1 |
| Trânsito | `httpx` com verificação TLS padrão. O `RunContext` falha ao iniciar se `GDAL_HTTP_UNSAFESSL` estiver definida ou se `verify=False` for pedido por configuração. | NFR3.4, NFR3.8(a) |
| Saída | Um filtro do `logging`, o construtor de `PipelineStageError` e o `OutputWriter` passam todo texto por `redact_text`, e todo mapeamento por `redact_mapping`. URLs externas passam por `sanitize_url`. | NFR3.3 |
| Repositório | `.gitignore` do repositório e `.gitignore` interno da saída, pre-commit com `detect-secrets` e `check-added-large-files`. | NFR3.2, NFR8.1 |
| Dependências | Arquivo de bloqueio com hashes, `pip-audit` na CI. | NFR3.6 |

## Redação (módulo `redaction`)

- `SensitiveValue`: `__repr__`, `__str__` e `__format__` devolvem `***`. O valor só sai por `reveal()`, chamado apenas dentro dos adaptadores.
- `SensitiveUrl`: guarda a URL bruta em memória. `__str__` devolve `sanitize_url`, que mantém esquema, host e caminho e remove credenciais, query e fragmento.
- `redact_text`: mascara os valores conhecidos de `SensitiveValue` (registrados no `RunContext`) e padrões de token, `Authorization: ...` e parâmetros assinados. A lista de valores conhecidos é a defesa contra um token que não segue padrão.

## Leitura autenticada por rasterio e GDAL (NFR3.8)

```text
with rasterio.Env(GDAL_HTTP_TIMEOUT=t, GDAL_HTTP_CONNECTTIMEOUT=t,
                  GDAL_HTTP_MAX_RETRY="0", <opções de autenticação da sonda>):
    abrir(href) e ler a janela      # a política de tentativas do RunContext envolve este bloco
```

- As opções de autenticação são aplicadas só dentro do bloco e removidas ao sair. O mecanismo (cabeçalho, cookie ou token) é o que a sonda de acesso real confirma (OQ1, ADR-008), e os nomes das variáveis do `.env` são definidos então.
- Nunca se grava credencial na URL nem no ambiente do processo.
- Regras para o resultado da sonda (OQ1), cada caso com o seu controle:
  - **Cabeçalho ou token de portador:** vai em `GDAL_HTTP_HEADERS` dentro do `rasterio.Env`, sem URL nem cookie.
  - **Sessão por cookie:** o arquivo de cookies do GDAL (`GDAL_HTTP_COOKIEJAR`) é criado em um diretório temporário privado (permissão 0700), apagado ao sair do bloco, e fica fora da pasta de saída e do repositório.
  - **URL assinada pelo provedor:** o endereço assinado fica em `SensitiveUrl`, só em memória, com validade curta. Nunca vai para log, resumo, procedência (só `sanitize_url`) nem arquivo. Se a assinatura exigir gravar a URL, a sonda para e informa.
  - **Autenticação básica ou por `.netrc`:** não é usada, porque grava credencial em arquivo ou na URL.
- A sonda registra o mecanismo escolhido em `DependencyStatus` sem valores, e os nomes das variáveis do `.env` ficam documentados em `.env.example`.
- `CPL_DEBUG` e `CURL_VERBOSE` ficam desligados, e o `RunContext` falha ao iniciar se estiverem ativos.
- O manipulador de erros do GDAL e as exceções do `rasterio` passam por `redact_text` antes de virar `PipelineStageError`.

## Validação de entrada (NFR3.5)

Validadores únicos em `aoi.py` e `config.py`, chamados na borda e antes de qualquer rede: bbox, GeoJSON (tipo e geometria, sem limite fixo de tamanho), data de referência, TOML e `--output-dir`. O MTL é lido como JSON, e só os campos numéricos esperados são usados. Nada vira comando de shell.

## Ameaças e controles

| Ameaça | Controle |
|---|---|
| Segredo em log, exceção, resumo ou mensagem do GDAL | `redaction` em todas as saídas, teste de isca (NFR3.3, NFR3.8) |
| TLS desligado por configuração herdada | Verificação de início (NFR3.4, NFR3.8(a)) |
| Credencial commitada ou saída commitada | `.gitignore` duplo, `detect-secrets`, arquivos grandes (NFR3.2, NFR8.1) |
| MTL ou resposta de catálogo adulterados | TLS ativo e validação de tipo e de faixa dos coeficientes (BR2.7, BR3.12) |
| Dados simulados mascarando falha | Falha nomeando a dependência (NFR2.2) |
