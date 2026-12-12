# Avaliação de User Stories — Urban Heat Island Analyzer

## Decisão

**Executar.**

## Justificativa

O produto é uma CLI usada por pessoas (analista urbano e cientista de dados) que recebem saídas concretas: polígonos de ilhas de calor, mapa de calor H3, PNG e relatório com sugestões de mitigação. O pipeline tem etapas encadeadas com regras de negócio próprias (seleção de cena, limiar estatístico, ranking, similaridade). Histórias com critérios Given/When/Then dão a cada etapa um resultado verificável e alimentam os testes da equipe (test-after, 80% de cobertura em `src/`) [memory:M1].

## Fatores considerados

- Tipo de projeto: greenfield, ferramenta analítica local de usuário único.
- Escopo voltado ao usuário: sim, pelas saídas (GeoJSON, PNG, relatório) e pelos parâmetros da CLI (FR1, FR8).
- Complexidade: moderada a alta na lógica (FR2 a FR7) e nos casos de borda (FR9).
- Coordenação entre equipes: não há.
- Walking skeleton: as histórias precisam permitir fatiar o primeiro corte de ponta a ponta (Landsat, LST e saída básica) antes de clustering, H3 e embeddings [memory:M1].

## Onde as histórias agregam mais valor

- Dar critérios verificáveis às regras de seleção de cena, detecção e ranking das ilhas.
- Tornar explícitas as condições de falha e de indisponibilidade de dependências (OQ1, OQ2), sem dados simulados nem modelos alternativos.
- Garantir a rastreabilidade dos requisitos FR1 a FR9 e NFR1 a NFR8 até as histórias.
