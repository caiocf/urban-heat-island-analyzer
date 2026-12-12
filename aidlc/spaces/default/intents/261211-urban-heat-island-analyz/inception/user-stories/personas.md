# Personas — Urban Heat Island Analyzer

## Sources

- [Q1] Duas personas: analista urbano e cientista de dados.
- Requisitos aprovados em `requirements.md` (FR1 a FR9, NFR1 a NFR8).

## Ana, analista urbana (prioridade 1)

- **Papel**: analista de planejamento urbano ou de clima urbano que usa os resultados do pipeline.
- **Objetivos**: identificar onde estão as ilhas de calor de uma cidade; entender qual cobertura do solo as acompanha; receber sugestões de mitigação fundamentadas no que foi detectado; comparar com padrões urbanos semelhantes no mundo.
- **Pontos de dor**: dados térmicos de satélite exigem processamento especializado; resultados sem fonte e sem data não servem para relatório; sugestões de mitigação genéricas, sem relação com o local, não ajudam.
- **Conforto técnico**: médio. Lê GeoJSON e mapas e executa uma CLI com parâmetros simples.
- **Frequência de uso**: por estudo de uma cidade ou área, algumas vezes por mês.

## Davi, cientista de dados (prioridade 2)

- **Papel**: cientista de dados geoespaciais que executa, configura e valida o pipeline.
- **Objetivos**: rodar o pipeline localmente de forma reproduzível; escolher a área e a data de referência; confirmar que as dependências externas (STAC, Overpass, Clay v1.5, base de embeddings) existem antes de depender delas; saber a procedência de cada resultado.
- **Pontos de dor**: dependências externas que mudam ou somem; falhas sem indicação da etapa; dados simulados ou modelos trocados sem aviso; credenciais espalhadas.
- **Conforto técnico**: alto. Usa Python, CLI, variáveis de ambiente e testes automatizados.
- **Frequência de uso**: diária durante a implementação e a validação, depois por execução.

## Relação entre as personas

Davi prepara e valida o pipeline; Ana consome as saídas e o relatório. As duas executam a mesma CLI local, sem multiusuário e sem autenticação [Q1].
