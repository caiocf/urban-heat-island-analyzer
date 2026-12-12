# Decisões de pilha tecnológica — U1 `u1-skeleton-lst`

## Sources

- `requirements.md`: NFR3, NFR4 (qualidade de código), NFR5, NFR6, NFR8; restrições de Python e CLI local.
- `functional-spec.md` e `rules.md` de U1: BR3.1 a BR3.12, BR4.2, BR4.9, BR4.10, BR5.3.
- `contract-summary.md`: C8 (portas), C10 (PNG e Markdown), C11 (MCP preferido, clientes diretos por configuração).
- `decisions.md`: ADR-003 (cliente MCP próprio), ADR-008 (leitura direta autenticada), ADR-009 (cálculo local).
- Práticas da equipe: pytest, coverage, Hypothesis, Black, Ruff, pre-commit, GitHub Actions, `.env` para segredos, test-after.
- As versões abaixo não foram instaladas nem testadas nesta etapa. Elas são confirmadas e fixadas em um arquivo de bloqueio na geração de código.

## Decisões

| Área | Escolha | Requisitos | Alternativa considerada |
|---|---|---|---|
| Linguagem | Python 3.12 ou 3.13, fixado na geração de código (NFR4.5). A máquina tem Python 3.15.2: só se usa essa versão se todas as bibliotecas tiverem pacote e a suíte passar nela. | NFR4 | Fixar 3.12 e ignorar a instalada |
| Pacote | `pyproject.toml`, layout `src/urban_heat_island/`, comando `uhi-analyzer` | NFR4 | Scripts soltos: sem testes de importação nem instalação |
| Leitura e escrita de raster, CRS | `rasterio` (leitura por janela de GeoTIFF e COG, escrita georreferenciada) | NFR5.4, NFR8.2, NFR6 | GDAL direto: mais difícil de instalar |
| Cálculo | `numpy`, precisão dupla | NFR1.1, NFR6.2 | Pure Python: lento sem ganho |
| Conversão de coordenadas | `pyproj`, módulo único de CRS de U1 (D4) | BR3.7 | Duplicar conversões em cada Unit |
| Geometrias e validação da área | `shapely` | NFR3.5 | Validação manual: propensa a erro |
| PNG de temperatura | `matplotlib` com o backend sem janela (`Agg`) | NFR6.1 | Pillow: sem barra de legenda pronta |
| Cliente MCP | SDK oficial `mcp` para Python (cliente, transporte por processo local), dentro da implementação MCP das portas | ADR-003 | Cliente próprio do protocolo: reimplementa o protocolo |
| HTTP direto (MTL autenticado, STAC direto) | `httpx`, com timeout, TLS verificado e política de tentativas do `RunContext` | NFR3.4, NFR5.3 | `requests`: sem timeout total fino |
| Configuração | TOML por `tomllib` da biblioteca padrão; `python-dotenv` para o `.env` | NFR3.1 | JSON ou YAML: sem comentários ou dependência extra |
| Testes | `pytest`, `pytest-cov`, `hypothesis` | NFR4 | `unittest`: menos expressivo |
| Qualidade | `black`, `ruff`, `pre-commit` | NFR4 | Só CI: falha tarde |
| CI | GitHub Actions: Black, Ruff, testes com `--cov=src --cov-fail-under=80`, auditoria de dependências | NFR4, NFR3.6 | Outro serviço: a equipe já usa GitHub Actions |

## Requisitos de qualidade de código

| ID | Requisito | Verificação |
|---|---|---|
| NFR4.1 | Cobertura de linhas de pelo menos 80% em `src/`. A suíte e a CI falham abaixo disso, e o piso não é reduzido para passar. | `pytest --cov=src --cov-fail-under=80` na CI e localmente. |
| NFR4.2 | Black e Ruff passam em pre-commit e na CI. Funções públicas de `src/` têm anotações de tipo. | Hooks do pre-commit e etapa de CI. |
| NFR4.4 | [Execução adiada para a etapa final de integração por ADR-011, aprovado pela pessoa: até lá o skeleton fica com a aceitação com dados reais pendente, o teste aparece como `skipped` e nunca como aprovado, e a verificação do skeleton usa o modo sintético rotulado.] O walking skeleton só é aceito com dados reais depois de um teste de integração com dados reais do Landsat passar: a sonda de acesso real (BR3.12) e o corte completo sobre `--bbox -105.00 39.74 -104.96 39.78`, com credenciais do `.env`, gerando o PNG e o resumo com pixels válidos, código de saída 0 e o pico de memória registrado. O resultado fica registrado como evidência do ponto de verificação. Teste que usa só fixtures não substitui esta aceitação. | Teste marcado `integration` executado localmente, com a saída guardada na pasta de saída e citada no ponto de verificação. Fora da CI, por exigir credenciais. |
| NFR4.5 | Interpretador e dependências são fixados durante a geração de código, depois de instaladas e testadas: `requires-python` e `.python-version` com a versão compatível escolhida (3.12 ou 3.13, a menos que todas as bibliotecas tenham pacote para a 3.15.2 instalada na máquina), e um arquivo de bloqueio com hashes gerado por `pip-tools` com as versões exatas. A instalação limpa a partir do arquivo de bloqueio e a suíte padrão passam. | Instalação em ambiente virtual novo e execução da suíte padrão; o arquivo de bloqueio versionado. |
| NFR4.3 | Os testes cobrem o caminho feliz e pelo menos dois casos de erro ou borda por módulo, e as propriedades de Hypothesis do plano aprovado que pertencem a U1 (NDVI em -1,0 a 1,0 e ida e volta de CRS), sem testes que passem sempre. | Revisão da suíte na geração de código. |

## Perfis de teste

- Padrão: testes unitários e de contrato, sem rede, com 100 exemplos por propriedade de Hypothesis.
- Estendido: até 1.000 exemplos por propriedade, ativado por variável de ambiente.
- Integração real: marcador `integration`, fora da suíte padrão e da CI, porque exige credenciais do `.env`. Roda o teste de acesso real (BR3.12) e o corte sobre a área de 0,04 por 0,04 grau.

## Limites conhecidos

- A autenticação do provedor Landsat e os nomes das variáveis de credencial dependem da sonda de acesso real (OQ1). A escolha de `httpx` e de `rasterio` para ativos autenticados é confirmada na sonda.
- O SDK `mcp` e a forma de iniciar os servidores MCP instalados (comando e argumentos) são confirmados contra as configurações reais do ambiente antes de a implementação MCP ser concluída. Enquanto isso, a configuração aceita o cliente direto.
- Docker é planejado pela equipe, mas fica fora de U1 (`requirements.md`, fora de escopo).
