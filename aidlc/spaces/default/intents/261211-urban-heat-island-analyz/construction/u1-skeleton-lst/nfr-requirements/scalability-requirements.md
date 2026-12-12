# Requisitos de escalabilidade — U1 `u1-skeleton-lst`

## Sources

- `requirements.md`: NFR5 (sem limite de tempo), NFR8 (dados volumosos) e as restrições de execução local de usuário único.
- `unit-of-work.md` e `functional-spec.md` de U1: um pacote, um processo, uma cena por execução.
- `rules.md`: BR3.1 (leitura por janela) e BR4.10 (escrita atômica).
- `contract-summary.md`: C8 (`RunContext` sem estado global) e C10 (arquivos de saída).

## Requisitos

| ID | Requisito | Alvo mensurável |
|---|---|---|
| NFR8.1 | Os dados volumosos e gerados nunca entram no git, em qualquer pasta de saída. O raster local de cada execução fica em `<output-dir>/work/<run_id>/`. Três camadas: (a) o `.gitignore` do repositório cobre `output/`, `work/`, `*.tif`, `*.tiff`, `.env` e `.env.*` (menos `.env.example`); (b) ao criar a pasta de saída, a CLI grava nela um `.gitignore` com `*`, de forma atômica e só se não existir, o que protege uma pasta de saída personalizada, dentro ou fora do repositório; (c) o pre-commit tem a verificação de arquivos grandes (`check-added-large-files`, acima de 5 MB). | Testes: o `.gitignore` do repositório tem as entradas; uma execução com `--output-dir` personalizado cria o `.gitignore` interno; `git check-ignore` confirma que o resumo, o PNG, o `run.log` e o raster são ignorados. |
| NFR8.2 | O volume lido é limitado à janela da área de interesse: só as bandas 10, 4, 5 e QA_PIXEL, por leitura de janela, nunca a cena inteira. | Teste confere que a leitura pede só a janela calculada (BR3.1). |
| NFR8.3 | O volume de pixels segue a área de interesse aprovada, sem limite fixo de pixels. O consumo de memória é medido como objetivo (NFR5.4, em `performance-requirements.md`), não como recusa. | O pico de memória é registrado em toda execução. |

## Projeção de carga e crescimento

| Dimensão | Valor | Observação |
|---|---|---|
| Usuários simultâneos | 1 | Ferramenta local |
| Execuções simultâneas | 1 por pasta de saída | Duas execuções na mesma pasta de saída não são suportadas; a escrita atômica evita arquivo parcial, mas o último a gravar vence |
| Cenas por execução | 1 | Sem série temporal nem mosaico |
| Janela de pixels | Corte: cerca de 17.000 pixels (0,04 grau, cerca de 133 por 129); Denver: cerca de 1,3 milhão (1.140 por 1.110, a 30 m) | Sem limite fixo; memória medida (NFR5.4) |
| Crescimento dos Units seguintes | U2 a U5 reutilizam `RunContext`, portas e módulo de CRS | Sem mudança de capacidade em U1 |

## Estratégia de escala

Não há escala horizontal, filas nem fragmentação: a ferramenta é local e sequencial. Se a medição de memória mostrar que uma área grande passa do objetivo, a saída é processar a janela em faixas. Isso só entra se a pessoa aprovar, e não faz parte do escopo atual.
