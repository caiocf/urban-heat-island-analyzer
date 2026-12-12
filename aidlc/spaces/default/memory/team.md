# Team-Level Rules

> This team's affirmed practices and corrections. Loaded after `org.md` as
> strict-additive guidance.
> Populated by the practices-discovery affirmation gate. Edit at the gate,
> not directly.

## Way of Working

Usamos **desenvolvimento baseado em trunk** neste projeto. O código é integrado
diretamente ao branch `main` — sem Pull Requests formais. Branches de vida curta
podem ser usados para isolamento pontual, mas devem ser mesclados ao `main` o quanto
antes e nunca vivem por mais de um dia de trabalho.

- **Integration branch**: main
- **Changes reach main**: by direct push

O histórico do `main` é mantido simples e linear. Não há processo de revisão de
código obrigatório via PR; a qualidade é garantida pelos hooks de pre-commit
(Black, Ruff) e pelo pipeline de CI que roda a suite de testes a cada push.

---

## Walking Skeleton

Construímos o *walking skeleton* antes de qualquer outra funcionalidade. Para este
projeto, o esqueleto mínimo de ponta a ponta abrange:

1. Busca e download de uma cena Landsat real via API (NASA EarthData / USGS EarthExplorer).
2. Cálculo da Temperatura da Superfície Terrestre (LST) para uma área geográfica pequena.
3. Exibição de um resultado legível (mapa ou arquivo CSV) que comprove a integração
   de ponta a ponta do pipeline.

O clustering espacial, a indexação H3 e os embeddings de padrões urbanos são
implementados somente após o esqueleto ser validado. Essa abordagem reduz o risco
de descobrir tardiamente incompatibilidades entre as bibliotecas de processamento
geoespacial (GDAL, rasterio, shapely, h3, sentence-transformers).

---

## Testing Posture

Adotamos a abordagem **test-after** como padrão para este projeto de ciência de dados
geoespacial: o código de produção é implementado primeiro; os testes são escritos e
executados em seguida.

- **Methodology**: test-after
- **Methodology evidence**: Team chose test-after for this data-science pipeline; external APIs (NASA EarthData) and large raster datasets make writing failing tests before stable pipeline code costly.
- **Ordering**: implement each component layer, then write and run that layer's tests.
- **Cobertura mínima**: piso de 80% de cobertura de linhas no código de lógica de
  negócio (módulos em `src/`); o pipeline de CI falha se a cobertura regredir abaixo
  desse piso. Código de exploração em notebooks não está sujeito ao piso obrigatório.
- **Ferramentas**: pytest como executor de testes; coverage.py para medição de cobertura
  de linhas; relatório integrado ao GitHub Actions.
- **Tipos de teste**:
  - Unitários: funções de cálculo de LST, transformações de índice H3, lógica de
    clustering com dados de entrada fixos (fixtures determinísticas).
  - De integração: chamadas reais à API Landsat/USGS sobre um conjunto de dados pequeno
    e estável (fixture geográfica de bounding box reduzido).
- **Execução em CI**: a suite completa roda a cada push para `main`.

---

## Guard Policy

<!-- Affirmed by the team. Mode: strict, relaxed, or off. Strict here holds for every intent, whatever one person asks in chat; relaxed or off here applies to every intent whose policy came from its scope, unless project.md or the person sets another; changing this line changes it. A section under the retired Change Control heading, written by an earlier release, is still read. -->

## Deployment

Este projeto é uma **ferramenta analítica / pipeline de dados**, não um serviço web
de produção contínua. Por enquanto, a execução é local — sem pipeline de deploy
automatizado.

- **Ambiente atual**: execução local via linha de comando ou notebook Jupyter.
- **Containerização planejada**: o pipeline será containerizado com Docker para
  garantir a reprodutibilidade das dependências geoespaciais (GDAL, rasterio,
  shapely), que são notoriamente difíceis de instalar manualmente.
- **Sem deploy automatizado nesta fase**: não há CD pipeline, publicação em registro
  de contêineres ou agendamento automatizado de execução configurado atualmente.
- **Segredos e configuração**: credenciais de API (NASA EarthData, USGS e eventuais
  serviços cloud) são gerenciadas via variáveis de ambiente em arquivos `.env` locais —
  nunca versionados. Um arquivo `.env.example` documenta todas as variáveis
  necessárias para executar o pipeline.

---

## Code Style

Seguimos as convenções idiomáticas de Python para projetos de ciência de dados e
processamento geoespacial.

- **Formatador**: [Black](https://black.readthedocs.io/) — estilo sem configuração,
  aplicado automaticamente.
- **Linter / import sorter**: [Ruff](https://docs.astral.sh/ruff/) — substitui Flake8
  + isort com velocidade superior; configurado em `pyproject.toml`.
- **Naming**: `snake_case` para variáveis, funções e módulos; `PascalCase` para
  classes; constantes em `UPPER_SNAKE_CASE`.
- **Type hints**: uso encorajado em funções públicas de módulos de lógica de negócio
  (`src/`).
- **Pre-commit hooks**: Black e Ruff executados localmente antes do commit via
  `pre-commit`; o pipeline de CI também os executa a cada push para garantir
  consistência.
- **Notebooks**: aceitos para exploração e visualização; código de produção
  reutilizável é extraído para módulos Python em `src/`.
## Forbidden

<!-- Team-specific forbidden patterns -->

## Mandated

<!-- Team-specific mandates -->

## Corrections

<!-- Self-learning loop appends here. -->
