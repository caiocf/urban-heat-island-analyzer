# Design de escalabilidade — U1 `u1-skeleton-lst`

## Sources

- `scalability-requirements.md` de U1 (NFR8.1 a NFR8.3) e `performance-requirements.md` (NFR5.4).
- `security-requirements.md` (NFR3.2) e `tech-stack-decisions.md` (pre-commit).
- `functional-spec.md` (BR3.1, BR4.10, BR5.8) e `contract-summary.md` (C10 arquivos de saída).

## Arquitetura de escala

Processo único, sequencial e sem estado entre execuções. Sem balanceamento, partição, fila nem escala automática: ferramenta local de usuário único, uma cena por execução. O volume é limitado só pela área de interesse aprovada, e o consumo de memória é medido (NFR5.4, NFR8.3).

## Controle de dados gerados no git (NFR8.1)

| Camada | Mecanismo |
|---|---|
| Repositório | `.gitignore` com `output/`, `work/`, `*.tif`, `*.tiff`, `.env`, `.env.*` e a exceção `!.env.example` |
| Pasta de saída | `outputs.ensure_output_dir()` cria a pasta e grava nela `.gitignore` com `*`, de forma atômica e só se não existir (BR5.8). Protege qualquer `--output-dir`, dentro ou fora do repositório. |
| Commit | `pre-commit` com `check-added-large-files` (5 MB) e `detect-secrets` |

## Limiares de capacidade

Nenhum gatilho automático. Dois sinais para decisão humana: pico de memória acima de 1.536 MB (aviso no log) e tempo total muito acima da referência do corte (comparação manual).
