# Perguntas de Práticas de Equipe — Urban Heat Island Analyzer

Este arquivo captura as respostas da equipe sobre como o projeto será conduzido.
Preencha cada [Answer]: com a letra da opção escolhida ou com um texto livre quando indicado.

---

## Área 1: Forma de Trabalho (Pipeline/Release Engineer)

### Q1 — Estratégia de branches

Como as alterações de código serão integradas ao projeto?

A. Desenvolvimento baseado em trunk — todos fazem commit diretamente em `main` (ou branches de vida curta, 1-2 dias) e integramos continuamente.
B. GitHub Flow — `main` mais branches de funcionalidade com Pull Request; branches podem durar alguns dias a semanas.
C. GitFlow — `main` + `develop` + branches `feature/*`, `release/*`, `hotfix/*`; adequado para ciclos de release definidos.
X. Other (please specify)

[Answer]: A

---

### Q2 — Como as mudanças chegam ao branch principal?

A. Por Pull Request (revisão obrigatória antes de mesclar).
B. Por push direto ao branch principal (sem PR formal).
X. Other (please specify)

[Answer]: B

---

## Área 2: Walking Skeleton (Arquiteto / Desenvolvedor)

### Q3 — Construir uma fatia de ponta a ponta primeiro?

Um **walking skeleton** é uma versão mínima que percorre todo o caminho — do dado de entrada ao resultado final — construída primeiro para provar que as peças se conectam antes de as funcionalidades reais serem implementadas.

Para este projeto isso significaria: buscar uma imagem Landsat real → calcular a temperatura de superfície (LST) de uma pequena área → exibir um resultado básico, antes de implementar clustering, H3 ou embeddings.

A. Sim — construir o esqueleto de ponta a ponta primeiro para validar a integração das partes.
B. Não — cada componente (ingestão, cálculo LST, clustering, embeddings) pode ser desenvolvido e validado separadamente.
X. Other (please specify)

[Answer]: A

---

## Área 3: Postura de Testes (Desenvolvedor / Quality Engineer)

### Q4 — Metodologia de testes

Como os testes serão escritos em relação ao código de produção?

A. Test-after — implementar o código primeiro, depois escrever os testes para cobri-lo.
B. TDD (Test-Driven Development) — escrever o teste que falha primeiro, depois o código mínimo para fazê-lo passar.
C. BDD (Behavior-Driven Development) — descrever o comportamento em cenários Given/When/Then antes de implementar.
X. Other (please specify)

[Answer]: A

---

### Q5 — Cobertura de testes e execução em CI

Qual é o nível mínimo aceitável de cobertura de linhas e quando os testes devem ser executados?

A. Sem piso definido — os testes rodam em CI mas sem percentual mínimo obrigatório.
B. 70% de cobertura de linhas — gatilho de falha se regredir abaixo disso.
C. 80% de cobertura de linhas — padrão do escopo `classic`; falha em CI se regredir.
D. Cobertura mais alta (> 80%) — especificar no campo "Other".
X. Other (please specify)

[Answer]: C

---

## Área 4: Deploy e Ambientes (Pipeline/Release Engineer)

### Q6 — Estratégia de deploy

Como o código revisado e aprovado chegará a um ambiente de execução?

A. Script de deploy local / manual — o desenvolvedor executa o deploy a partir da sua máquina.
B. GitHub Actions (ou similar) — pipeline de CI/CD automatizado dispara no merge para `main`; deploy para staging automático, produção com aprovação manual.
C. Containerizado (Docker) — imagem construída em CI, publicada em registro, executada onde for necessário (máquina local, servidor, cloud).
D. Apenas testes e artefatos locais por enquanto — sem deploy automatizado nesta fase.
X. Other (please specify)

[Answer]: D

---

### Q7 — Gerenciamento de ambientes e segredos

Como credenciais de API (NASA EarthData, serviços cloud) e parâmetros de ambiente serão gerenciados?

A. Variáveis de ambiente no `.env` local (nunca versionadas); documentar no `README` quais são necessárias.
B. Gerenciador de segredos (AWS Secrets Manager, HashiCorp Vault) — integrar diretamente no pipeline.
C. Arquivo de configuração por ambiente (`.env.staging`, `.env.prod`) excluídos do git.
X. Other (please specify)

[Answer]: A

---

## Área 5: Estilo de Código (Desenvolvedor)

### Q8 — Ferramentas de formatação e linting

Quais ferramentas de qualidade de código serão aplicadas?

A. Black (formatador) + Ruff (linter/import sorter) — padrão moderno para Python; executar como pré-commit hook e em CI.
B. Black + Flake8 + isort — combinação clássica.
C. Sem ferramenta definida por enquanto — cada desenvolvedor usa sua preferência.
X. Other (please specify)

[Answer]: A

---