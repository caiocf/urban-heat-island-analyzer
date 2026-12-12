# AI-DLC com Kiro

AI-DLC (*AI-Driven Development Life Cycle*) é uma metodologia para conduzir o desenvolvimento de software com agentes de IA. A pessoa descreve a intenção e revisa as decisões. O agente faz perguntas, prepara artefatos e executa as etapas selecionadas conforme o perfil e a política de aprovação. O **AI-DLC Workflows** é a implementação dessa metodologia usada neste projeto. O **Kiro** é o ambiente em que o agente executa o workflow. [Introdução oficial ao AI-DLC Workflows](https://awslabs.github.io/aidlc-workflows/guide/00-introduction/)

O workflow registra a intenção, as decisões e o andamento em `aidlc/`. Cada trabalho tem um registro próprio, com um `aidlc-state.md` e os artefatos das fases executadas. Neste repositório, o perfil **Classic** foi usado para o analisador de ilhas de calor. O [registro do projeto](../../aidlc/spaces/default/intents/261211-urban-heat-island-analyz/aidlc-state.md) permite conferir quais etapas avançaram e quais ficaram pendentes. [Perfis oficiais](https://awslabs.github.io/aidlc-workflows/guide/workflow-profiles/)

## Fases e etapas

A apresentação original da AWS descreve três fases centrais: concepção, construção e operação. O AI-DLC Workflows usado aqui organiza o ciclo em cinco fases ao explicitar também a inicialização e a ideação. [Metodologia da AWS](https://aws.amazon.com/blogs/devops/ai-driven-development-life-cycle/) · [Fases do AI-DLC Workflows](https://awslabs.github.io/aidlc-workflows/guide/04-phases-and-stages/)

| Fase | Exemplos de etapas | O que fica registrado |
| --- | --- | --- |
| **Inicialização** | Preparar o workspace, identificar o projeto e criar o estado inicial. | Registro de trabalho e plano de execução. |
| **Ideação** | Capturar a intenção, avaliar viabilidade e delimitar o escopo. | Problema, restrições e proposta de escopo. |
| **Concepção (Inception)** | Analisar requisitos, detalhar histórias, desenhar o domínio e planejar unidades de trabalho e contratos. | Requisitos, decisões de arquitetura e plano de entrega. |
| **Construção** | Detalhar unidades, gerar código, compilar e testar. Configurar CI quando prevista no escopo. | Implementação, testes e evidências de execução. |
| **Operação** | Planejar ou executar implantação, observabilidade e validação em operação, conforme o perfil. | Evidências operacionais, configuração e ações de acompanhamento. |

O perfil determina quais etapas entram no plano. Por exemplo, **Classic** vai até construção e testes e geralmente dispensa Ideação e Operação. Os pontos de revisão e aprovação dependem do plano e da configuração escolhidos. Conferir o estado gravado ajuda a diferenciar uma fase planejada de uma etapa realmente executada. [Fases e etapas oficiais](https://awslabs.github.io/aidlc-workflows/guide/04-phases-and-stages/) · [Referência de cada etapa](https://awslabs.github.io/aidlc-workflows/reference/04-stages/)

## Perfis de workflow com exemplos

O perfil, chamado de `scope` no registro do AI-DLC, define quais etapas entram no plano e a profundidade padrão dos artefatos e testes. O quadro usa exemplos do analisador para mostrar como escolher. [Perfis oficiais do AI-DLC](https://awslabs.github.io/aidlc-workflows/guide/workflow-profiles/)

| Perfil | Quando usar | Exemplo de trabalho |
| --- | --- | --- |
| **Classic** · `/aidlc classic` | Concepção e construção por unidades, até compilar e testar. | Definir requisitos, desenhar a arquitetura e construir o analisador Landsat em etapas. Foi o perfil usado neste projeto. |
| **MVP** · `/aidlc mvp` | Primeira versão utilizável de um produto, com desenho e construção, sem fase de operação. | Entregar uma CLI que recebe um GeoTIFF de temperatura e exporta mapa, raster e resumo para os primeiros usuários. |
| **Express** · `/aidlc express` | Mudança pequena e bem compreendida, com um caminho curto até o código e os testes. | Acrescentar um CSV com mínimo, média e máximo ao resumo da CLI. |
| **PoC** · `/aidlc poc` | Verificar viabilidade técnica com o menor experimento útil. | Testar se a API M2M do USGS autoriza baixar os metadados de uma cena Landsat. |
| **Feature** · `/aidlc feature` | Funcionalidade que precisa percorrer o ciclo até implantação e operação. | Adicionar mapas interativos a um serviço GeoAI em produção, com plano de deploy e acompanhamento. |
| **Enterprise** · `/aidlc enterprise` | Trabalho de maior risco, com exigência de conformidade, auditoria ou evidência operacional. | Implantar uma plataforma geoespacial com dados restritos e controles verificáveis de acesso e rastreabilidade. |
| **Bugfix** · `/aidlc bugfix` | Corrigir um defeito conhecido com verificação de regressão. | Corrigir um recorte que perde uma faixa de pixels na borda e testar o mesmo caso. |
| **Refactor** · `/aidlc refactor` | Melhorar a estrutura do código preservando o comportamento. | Separar a leitura dos rasters da renderização, preservando os parâmetros e as saídas da CLI. |
| **Infra** · `/aidlc infra` | Trabalhar em ambientes, infraestrutura como código ou base de implantação. | Provisionar o ambiente de execução de um serviço que publica mapas. |
| **Security Patch** · `/aidlc security-patch` | Tratar uma vulnerabilidade específica. | Atualizar uma dependência afetada por um CVE e verificar se a leitura dos GeoTIFFs continua funcionando. |
| **Workshop** · `/aidlc workshop` | Conduzir uma atividade prática em grupo com facilitação. | Dividir um lab GeoAI em equipes de descoberta de cenas, processamento e visualização. |

**Como escolher entre Classic, MVP e PoC.** Use **Classic** para acompanhar requisitos, desenho e implementação por unidades, como no percurso deste repositório. Use **MVP** quando o objetivo for entregar um primeiro recorte utilizável a alguém. Comece com **PoC** quando uma dúvida técnica, como o acesso aos pixels Landsat, ainda puder inviabilizar a entrega.

Para iniciar com um perfil, informe-o junto da intenção no chat do Kiro. Por exemplo:

```text
/aidlc poc Verifique se consigo consultar as opções de download de uma cena Landsat conhecida pela API M2M do USGS. Registre a evidência de sucesso ou o ponto de falha.
```

## Instalar e iniciar no Kiro

1. Instale o Kiro IDE ou CLI e entre na sua conta. Para instalar o AI-DLC no macOS, Linux ou WSL, baixe e execute o instalador oficial. No Windows nativo, siga a versão PowerShell do guia. [Instalação oficial](https://awslabs.github.io/aidlc-workflows/guide/18-install-and-lifecycle/)

   ```bash
   aidlc_install_dir="$(mktemp -d)"
   curl -fsSL https://github.com/awslabs/aidlc-workflows/releases/latest/download/install.sh \
     -o "$aidlc_install_dir/install.sh"
   sh "$aidlc_install_dir/install.sh"
   ```

2. Feche e reabra o Kiro e o terminal após a instalação. Na raiz do projeto, configure o ambiente e verifique a instalação. Se a pasta já estiver configurada, use `aidlc config --harness kiro --dry-run` para revisar as alterações antes de aplicá-las. [Guia oficial do Kiro](https://awslabs.github.io/aidlc-workflows/guide/harnesses/kiro/)

   ```bash
   aidlc config --harness kiro
   aidlc doctor
   ```

3. No Kiro IDE, selecione o agente **aidlc** no chat. No terminal, a integração atual usa `kiro-cli --v3` na pasta do projeto. Rode `/aidlc --doctor` no chat e depois descreva o trabalho. Para outro ambiente, escolha o identificador correspondente em `aidlc config --harness`. O comando de chat também pode variar. [Primeiros passos oficiais](https://awslabs.github.io/aidlc-workflows/guide/01-getting-started/)

O AI-DLC é necessário para conduzir o workflow. Para rodar apenas a CLI deste repositório, siga o [guia de execução local](../execucao-local.md).

## Exemplo mínimo de interação

O diálogo abaixo é ilustrativo. Para experimentar, use uma pasta separada ou um novo projeto. O exemplo considera uma CLI em Python sem dependências externas, para facilitar a verificação.

| Momento | Exemplo de mensagem no chat |
| --- | --- |
| Intenção | `/aidlc Crie uma CLI Python que leia um CSV com a coluna temperatura_c e imprima quantidade, mínimo, média e máximo.` |
| Esclarecimento | “Use Python 3.12 e a biblioteca padrão. Rejeite entradas inválidas com uma mensagem legível e código de saída diferente de zero. Inclua um CSV de exemplo.” |
| Revisão | “Aprovo o requisito se os testes cobrirem arquivo válido, coluna ausente e arquivo vazio. Mostre o desenho e as tarefas antes de implementar.” |
| Construção | Depois de revisar e aprovar o plano, peça: “Implemente a CLI, rode os testes e me mostre o comando e o resultado.” |

Um critério de aceitação simples é executar o comando abaixo e obter contagem **3**, mínimo **20 °C**, média **25 °C** e máximo **30 °C**. Os nomes dos arquivos fazem parte do exemplo e podem ser definidos durante o desenho.

```bash
printf 'temperatura_c\n20\n25\n30\n' > amostra.csv
python3 resumo_temperatura.py amostra.csv
python3 -m unittest discover
```

Ao revisar a entrega, confira o código, a saída do comando e o resultado dos testes. Depois, compare a entrega com o estado e os artefatos gravados pelo workflow. [Exemplos de comandos do AI-DLC](https://awslabs.github.io/aidlc-workflows/guide/12-cli-commands/)

## AI-DLC e SDD no Kiro

**SDD** (*Spec-Driven Development*) é a prática de orientar a implementação por especificações revisáveis. A tabela compara o **AI-DLC Workflows** com o modo **Specs do Kiro**, que é uma implementação de SDD.

| Ponto | Specs do Kiro | AI-DLC Workflows |
| --- | --- | --- |
| Escopo | Feature ou correção com requisitos, desenho e tarefas. | Trabalho estruturado em fases, com perfis que selecionam quais etapas executar. |
| Artefatos | Em uma Feature Spec, `requirements.md`, `design.md` e `tasks.md`. | Estado, artefatos por fase e unidade, decisões e evidências de revisão, conforme o plano. |
| Revisões | A Feature Spec oferece revisões entre os artefatos. A Quick Spec reúne requisitos, desenho e tarefas em uma passagem. | O perfil, a configuração e as decisões humanas determinam os pontos de revisão e aprovação. |
| Uso prático | Uma Feature Spec costuma ser suficiente para uma entrega de escopo bem definido. | O registro por fases e unidades ajuda quando há múltiplas dependências, decisões de arquitetura, necessidade de retomada ou operação. |

[Documentação oficial de Specs do Kiro](https://kiro.dev/docs/specs/) · [Feature Specs](https://kiro.dev/docs/specs/feature-specs/) · [Quick Spec](https://kiro.dev/docs/specs/quick-plan/) · [Perfis do AI-DLC](https://awslabs.github.io/aidlc-workflows/guide/workflow-profiles/)

### Pontos de atenção

- **Dimensione o processo ao trabalho.** Escolha um perfil compatível com a complexidade e combine o que precisa ser aprovado. Mais etapas podem significar mais tempo de revisão e consumo de créditos no agente.
- **Valide integrações cedo.** Se uma API, credencial ou base externa for essencial, teste um exemplo pequeno antes de implementar as etapas que dependem dela. Neste projeto, encontrar uma cena no catálogo Landsat e baixar seus pixels autenticados exigiram verificações diferentes.
- **Use uma fonte principal para as decisões.** Se combinar artefatos de Specs e AI-DLC, deixe claro qual documento prevalece em caso de mudança. Atualize requisitos e testes quando uma decisão mudar.
- **Registre evidências de execução.** Um artefato aprovado documenta a decisão. O resultado da CLI e os testes mostram o que já funcionou e em qual ambiente. O [relato desta experiência](../../aidlc/spaces/default/intents/261211-urban-heat-island-analyz/relato-kiro.md) registra o ponto de interrupção e os 722 créditos Kiro informados pelo autor.

## Referências oficiais

- [Metodologia AWS AI-DLC](https://aws.amazon.com/blogs/devops/ai-driven-development-life-cycle/)
- [Documentação do AI-DLC Workflows](https://awslabs.github.io/aidlc-workflows/)
- [Repositório oficial do AI-DLC Workflows](https://github.com/awslabs/aidlc-workflows)
- [Como usar AI-DLC no Kiro](https://awslabs.github.io/aidlc-workflows/guide/harnesses/kiro/)
