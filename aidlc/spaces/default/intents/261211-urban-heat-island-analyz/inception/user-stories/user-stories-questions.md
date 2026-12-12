# Plano e Perguntas de User Stories — Urban Heat Island Analyzer

Este arquivo guarda o plano de histórias e as perguntas que preciso de você antes de escrevê-las.
Os requisitos aprovados (FR1 a FR9, NFR1 a NFR8) são a fonte; nenhuma funcionalidade nova entra aqui.

## Plano resumido

- Formato: "Como [persona], quero [objetivo], para que [benefício]", com critérios em Given/When/Then.
- Qualidade: cada história segue INVEST (independente, negociável, valiosa, estimável, pequena, testável).
- Prioridade: MoSCoW em cada história (Must Have, Should Have, Could Have, Won't Have). O limite do MVP só é decidido depois, em Delivery Planning.
- Aderência ao curso: nenhuma história cobre algo fora de REQ-1 a REQ-7.

---

## Q1. [Produto] Quais personas devem aparecer nas histórias?

Cada história precisa de uma persona. Mais personas dão mais histórias; o projeto é uma CLI local de usuário único.

A. Duas personas: analista urbano (quer identificar ilhas de calor e sugestões de mitigação) e cientista de dados (executa e configura o pipeline, valida dados e dependências).
B. Uma persona só: analista urbano que também executa o pipeline.
C. Três personas: as duas da opção A mais um gestor municipal que só lê o relatório.
X. Other (please specify)

[Answer]: A

---

## Q2. [Produto] Como dividir as histórias?

Isto define a forma da lista de histórias e a ordem em que o walking skeleton pode ser fatiado.

A. Por etapa do fluxo (área, cena Landsat, LST, uso do solo, detecção de ilhas e mapa H3, embeddings e similaridade, relatório e saídas, casos de borda), na ordem do pipeline.
B. Por persona (primeiro tudo do analista, depois tudo do cientista de dados).
C. Por requisito do curso (uma ou mais histórias por REQ-1 a REQ-7).
X. Other (please specify)

[Answer]: A

---

## Q3. [Produto] Qual o tamanho das histórias?

Histórias menores são mais fáceis de testar, mas aumentam a quantidade. A rastreabilidade exige que cada FR e NFR apareça em alguma história.

A. Uma história por grupo de requisitos (FR1 a FR9), cerca de 9 a 12 histórias, com os casos de borda como critérios de cada uma.
B. Histórias menores, cerca de 15 a 20, separando caminho feliz e casos de borda importantes (cena sem nuvem aceitável, nenhuma ilha detectada, limiar não confiável, dependência indisponível).
X. Other (please specify)

[Answer]: A

---

## Q4. [Produto] Qual prioridade dar às histórias de embeddings e similaridade global?

Elas dependem de itens que ainda precisam de validação técnica (OQ1 e OQ2: servidor `geo-embedding-search` e base global compatível com Clay v1.5). O curso inclui essa parte (REQ-6).

A. Todas as histórias do curso como Must Have, e a validação técnica (OQ1 e OQ2) como critério de aceitação delas.
B. Histórias de embeddings e similaridade como Should Have, e o restante como Must Have.
X. Other (please specify)

[Answer]: A

---