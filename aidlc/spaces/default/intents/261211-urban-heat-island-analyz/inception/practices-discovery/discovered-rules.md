# Regras Descobertas — Urban Heat Island Analyzer

> Restrições rígidas declaradas pela equipe durante a entrevista de práticas (Q1–Q8).
> Este arquivo alimenta as seções `## Mandated` e `## Forbidden` de
> `aidlc/spaces/default/memory/project.md` após a aprovação na porta de afirmação.

---

## Mandated

- ALWAYS usar variáveis de ambiente em arquivos `.env` locais para armazenar credenciais de API (NASA EarthData, USGS, serviços cloud); documentar todas as variáveis em `.env.example` no repositório.
- ALWAYS manter o piso de 80% de cobertura de linhas no código de lógica de negócio (`src/`); o pipeline de CI deve falhar se a cobertura regredir abaixo desse valor.
- ALWAYS executar Black e Ruff como pre-commit hooks antes de cada commit e no pipeline de CI a cada push para `main`.
- ALWAYS implementar o *walking skeleton* (Landsat fetch → cálculo LST → resultado básico) antes de clustering espacial, indexação H3 e embeddings.
- ALWAYS escrever e executar os testes de uma camada funcional antes de avançar para a camada seguinte (metodologia test-after por camada).

## Forbidden

- NEVER versionar credenciais de API, tokens de acesso ou chaves privadas em qualquer arquivo rastreado pelo git (incluindo arquivos `.env`).
- NEVER fazer commit de código de lógica de negócio (módulos em `src/`) sem cobertura de testes; código de exploração em notebooks é aceito sem piso obrigatório.
- NEVER incluir dados geoespaciais brutos de grande volume (imagens Landsat, shapefiles OSM completos) no repositório git; esses artefatos devem ser baixados pelo pipeline a partir das fontes originais ou de armazenamento externo.
