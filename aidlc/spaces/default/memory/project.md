# Project-Level Rules

> Project-specific specialisation and corrections. Loaded after `org.md` and
> `team.md` as strict-additive guidance.
> Populated by practices-discovery and the self-learning loop.
>
> Use sparingly: most teams don't need a project layer. Reach for it
> only when this specific project needs stable, durable guidance beyond the
> team practice (for example, package-specific release checks or an additional
> regression suite for a legacy component).

## Way of Working

<!-- Project-specific specialisation. Example: -->
<!-- This monorepo requires package-scoped branch names and a package owner -->
<!-- review in addition to the team's normal merge policy. -->
<!-- A project that merges into another branch than team.md names says so on its own line, read before team.md's: -->
<!-- - **Integration branch**: develop -->

## Walking Skeleton

<!-- Project-specific specialisation. Example: -->
<!-- The walking skeleton must exercise the legacy service adapter as well -->
<!-- as the new service boundary. -->

## Testing Posture

<!-- Project-specific specialisation. -->

## Guard Policy

<!-- Project-specific. Mode: strict, relaxed, or off. Strict here holds for every intent, whatever one person asks in chat; relaxed or off here applies to every intent whose policy came from its scope, unless the person sets another; changing this line changes it. A section under the retired Change Control heading, written by an earlier release, is still read. -->

## Deployment

<!-- Project-specific specialisation. -->

## Code Style

<!-- Project-specific specialisation. -->

## Tech Stack

<!-- Technology choices locked for this project. -->

## Decided

<!-- Decisions made in earlier stages that should not be re-asked. -->
<!-- Format: DECIDED: [decision] (Stage [slug], [date]) -->

## Scope Overrides

<!-- Custom scope rules for this project. -->

## Forbidden

<!-- Populated by practices-discovery affirmation gate. -->
<!-- Format: - NEVER [behavior] (affirmed [date]) -->
<!-- Example: - NEVER throw exceptions across service layer boundaries (affirmed 2026-05-17) -->

- NEVER versionar credenciais de API, tokens de acesso ou chaves privadas em qualquer arquivo rastreado pelo git (incluindo arquivos `.env`). (affirmed 2026-12-11)

- NEVER fazer commit de código de lógica de negócio (módulos em `src/`) sem cobertura de testes; código de exploração em notebooks é aceito sem piso obrigatório. (affirmed 2026-12-11)

- NEVER incluir dados geoespaciais brutos de grande volume (imagens Landsat, shapefiles OSM completos) no repositório git; esses artefatos devem ser baixados pelo pipeline a partir das fontes originais ou de armazenamento externo. (affirmed 2026-12-11)

## Mandated

<!-- Populated by practices-discovery affirmation gate. -->
<!-- Format: - ALWAYS [behavior] (affirmed [date]) -->
<!-- Example: - ALWAYS use Result<T,E> for fallible operations in service layer (affirmed 2026-05-17) -->

- ALWAYS usar variáveis de ambiente em arquivos `.env` locais para armazenar credenciais de API (NASA EarthData, USGS, serviços cloud); documentar todas as variáveis em `.env.example` no repositório. (affirmed 2026-12-11)

- ALWAYS manter o piso de 80% de cobertura de linhas no código de lógica de negócio (`src/`); o pipeline de CI deve falhar se a cobertura regredir abaixo desse valor. (affirmed 2026-12-11)

- ALWAYS executar Black e Ruff como pre-commit hooks antes de cada commit e no pipeline de CI a cada push para `main`. (affirmed 2026-12-11)

- ALWAYS implementar o *walking skeleton* (Landsat fetch → cálculo LST → resultado básico) antes de clustering espacial, indexação H3 e embeddings. (affirmed 2026-12-11)

- ALWAYS escrever e executar os testes de uma camada funcional antes de avançar para a camada seguinte (metodologia test-after por camada). (affirmed 2026-12-11)

## Corrections

<!-- Project-specific corrections from human feedback. -->
<!-- Format: NEVER/ALWAYS [behavior] (learned [date]) -->
