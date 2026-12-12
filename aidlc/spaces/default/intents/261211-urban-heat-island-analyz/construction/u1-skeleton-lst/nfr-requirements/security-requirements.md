# Requisitos de segurança — U1 `u1-skeleton-lst`

## Sources

- `requirements.md`: NFR3 (segredos), NFR8 (dados volumosos fora do git), FR1.4 (validação de entrada) e FR9.6 (sem dados simulados).
- `rules.md` e `functional-spec.md` de U1: BR1.3, BR3.12, BR4.3, BR4.4 e BR4.8.
- `contract-summary.md`: C8 (`RedactionPolicy`, `SensitiveValue`, `SensitiveUrl`) e C11 (portas externas).
- `decisions.md`: ADR-003 e ADR-008 (credenciais lidas só pelo `RunContext`).
- Práticas da equipe (`project.md`): nunca versionar credenciais; sempre usar `.env` e `.env.example`; nenhum dado bruto de grande volume no git.
- Contexto: ferramenta local de usuário único, sem autenticação própria, sem dados pessoais, sem requisito regulatório identificado.

## Requisitos

| ID | Requisito | Verificação |
|---|---|---|
| NFR3.1 | Credenciais vêm só de variáveis de ambiente, lidas de um `.env` local fora do git. São guardadas como `SensitiveValue` (mascaram `repr`, `str`, formatação, serialização e log) e lidas só pelo `RunContext`. Nenhum segredo em código, configuração TOML, argumento de CLI ou mensagem de erro. | Teste de contrato: um valor-isca em cada credencial não aparece em log, exceção, resumo, PNG, metadados nem `repr`. |
| NFR3.2 | `.env` e `.env.*` (menos `.env.example`) ficam no `.gitignore`, e o pre-commit e a CI têm uma verificação de segredos (`detect-secrets`). `.env.example` lista só os nomes das variáveis, sem valores. A proteção da pasta de saída está em NFR8.1. | Teste do repositório confere as entradas do `.gitignore` e a ausência de valores no `.env.example`; a verificação de segredos roda no pre-commit e na CI. |
| NFR3.3 | Toda saída externa passa pela política de redação: URLs sem credenciais, query nem fragmento; cabeçalhos sensíveis mascarados; tokens em texto livre mascarados. Vale para log, exceção, resumo, procedência, `DependencyStatus` e `effective_config`. | Teste com URL assinada, cabeçalho `Authorization` e token em texto livre em cada destino. |
| NFR3.4 | A verificação de certificado TLS fica sempre ativa em todo acesso HTTP. Nenhuma opção desliga a verificação. | Teste confere que o cliente HTTP é criado com verificação ativa e que não existe opção de configuração para desligá-la. |
| NFR3.5 | Entradas validadas na borda, antes de qualquer acesso à rede, conforme os requisitos aprovados (FR1.4, BR1.3, BR2.1): bbox, GeoJSON (só `Polygon`, `MultiPolygon`, `Feature` ou `FeatureCollection` de geometria única, sem limite fixo de tamanho), data de referência, arquivo de configuração e caminho de saída. Nenhuma entrada vira comando de shell. O MTL é lido como JSON por analisador seguro, e só os campos numéricos esperados são usados. | Testes de rejeição por campo (BR1.3, BR2.1) e teste com MTL malformado ou com campos extras. |
| NFR3.8 | Os mesmos requisitos de TLS, timeout, tentativas e redação valem para a leitura de raster por `rasterio` e GDAL, que abre os pixels reais. (a) A verificação TLS do GDAL nunca é desligada: nenhuma opção de configuração nem variável de ambiente do projeto define `GDAL_HTTP_UNSAFESSL`, e o `RunContext` falha ao iniciar se ela estiver ativa. (b) Tempos limite de conexão e de leitura recebem `call_timeout_seconds`, e as tentativas internas do GDAL ficam em 0, para que só a política do `RunContext` repita a leitura (NFR5.3). (c) A credencial chega ao GDAL por opções de sessão do `rasterio` aplicadas só ao bloco da leitura, nunca exportadas ao ambiente do processo nem escritas na URL. (d) A depuração do GDAL e do curl (`CPL_DEBUG`, `CURL_VERBOSE`) fica desligada, e toda mensagem de erro do GDAL passa por `redact_text` antes de virar exceção ou log. | Testes com um servidor HTTP local ou leitura simulada: opções de sessão aplicadas e removidas, `GDAL_HTTP_UNSAFESSL` rejeitada, valor-isca de credencial ausente de mensagens do GDAL e do log, número de tentativas igual ao da política. |
| NFR3.6 | Dependências com versões fixadas por arquivo de bloqueio com hashes (`pip-tools`), e a CI executa a auditoria `pip-audit` (aviso, sem bloquear a entrega do corte). | Etapa de CI presente e arquivo de bloqueio versionado. |

## Ameaças consideradas

| Ameaça | Mitigação |
|---|---|
| Vazamento de credencial ou URL assinada em log, resumo ou relatório | NFR3.1 e NFR3.3 |
| Credencial commitada por engano | NFR3.2; prática da equipe; `.env.example` só com nomes |
| GeoJSON ou configuração hostil (geometria patológica, JSON malformado) | NFR3.5; o consumo de memória é medido (NFR5.4) |
| Resposta do catálogo ou MTL adulterados | Validação de tipo e de faixa dos coeficientes (BR2.7, BR3.12); TLS ativo (NFR3.4) |
| Caminho de saída que sobrescreve arquivo alheio | Só arquivos com os nomes fixos do corte são gravados, de forma atômica, dentro de `--output-dir` (BR5.8) |
| Dados simulados mascarando falha de acesso | FR9.6: falha nomeando a dependência, sem substituição (BR4.8) |

## Autenticação, autorização e conformidade

Não há autenticação nem autorização próprias: a ferramenta roda localmente sob a conta de quem a executa. A única autenticação é a do cliente perante o provedor Landsat, com as credenciais de NFR3.1. Nenhum dado pessoal é tratado, e nenhum requisito regulatório foi identificado. Se a pessoa tiver restrições de uso dos dados do provedor, elas valem para quem executa a ferramenta.
