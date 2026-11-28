# SmellHive

Sistema multiagente que refatora *code smells* em Python. O [DPy](https://doi.org/10.5281/zenodo.14283946)
detecta os smells de um arquivo, e cada ocorrência vai para um agente especializado no tipo
dela, que usa um LLM para propor a refatoração. O sistema aplica as edições e só aceita o
resultado se o código compila, o smell sumiu e os testes continuam passando.

## Como funciona

### Arquitetura

![Arquitetura de componentes](docs/diagramas/arquitetura.png)

- **Análise:** o SmellDetector (DPy) encontra as ocorrências no arquivo, e o StructuralAnalyzer
  (AST) levanta a estrutura do código.
- **RefactorSupervisor:** ordena as ocorrências e entrega cada uma ao agente do tipo dela.
- **Agentes:** 11, um por smell. Leem o código com as CodeContextTools (AST e jedi) e geram a
  refatoração com o LLM.
- **Transformação:** aplica as edições, valida e faz o commit ou reverte. Cada execução
  trabalha numa cópia (`git worktree`), num branch próprio, sem alterar o projeto original.

### Refatoração de uma ocorrência

![Ciclo de vida de uma ocorrência](docs/diagramas/ciclo_de_vida_ocorrencia.png)

1. **Baseline:** os testes relacionados ao arquivo rodam antes da primeira tentativa.
2. **Raciocinando:** o agente consulta o código pelas ferramentas e devolve as edições.
3. **Aplicando e Validando:** a tentativa é aceita se **Sintaxe ∧ SmellRemovido ∧ Testes**.
4. **Falha:** o código é restaurado e o agente tenta de novo com o erro, até 5 vezes. Depois
   disso, a ocorrência fica **NãoResolvida**.
5. **Ignorada:** a ocorrência que some com a refatoração de outra.

<details>
<summary>Diagrama de sequência</summary>

![Sequência da refatoração](docs/diagramas/sequencia_refatoracao.png)

</details>

## Agentes

| Agente | Smell¹ | Descrição¹ | Técnica de refatoração² | Fonte |
| --- | --- | --- | --- | --- |
| ComplexConditionalAgent | Complex conditional | Uma instrução condicional complexa | Decompose Conditional | Fowler (1999; 2018) |
| ComplexMethodAgent | Complex method | Um método com alta complexidade ciclomática | Extract Method | Fowler (1999) |
| EmptyCatchAgent | Empty catch block | Um bloco *catch* (`except`) de exceção vazio | Make Error Handling Explicit (`logging` ou `contextlib.suppress`) | PEP 20 |
| LongIdentifierAgent | Long identifier | Um identificador de tamanho excessivo | Rename | Fowler (2018) |
| LongLambdaAgent | Long Lambda Function | Uma função lambda longa | Replace Lambda with Named Function | PEP 8 |
| LongMessageChainAgent | Long message chain | Um longo acesso em cadeia aos atributos de um objeto | Hide Delegate ou Extract Variable | Fowler (1999; 2018) |
| LongMethodAgent | Long method | Um método excessivamente longo | Extract Method | Fowler (1999) |
| LongParameterAgent | Long parameter list | Um método com uma longa lista de parâmetros | Introduce Parameter Object ou Preserve Whole Object | Fowler (1999; 2018) |
| LongStatementAgent | Long statement | Uma instrução excessivamente longa | Extract Variable | Fowler (2018) |
| MagicNumberAgent | Magic number | Um número sem explicação usado em uma expressão | Replace Magic Number with Symbolic Constant | Fowler (1999) |
| MissingDefaultAgent | Missing default | Uma instrução *switch* (`match`) sem o caso *default* (`case _`) | Add Default Case (`case _` com o comportamento atual) | PEP 636 |

¹ *Implementation smells* do DPy, com as descrições de Boloori e Sharma (2024), traduzidas.
Entre parênteses, o equivalente em Python.

² Nomes usados nos prompts dos agentes. As técnicas do EmptyCatch, LongLambda e MissingDefault
não estão em catálogo: os nomes são deste trabalho, com base nas PEPs indicadas.

### Configuração dos agentes

| Parâmetro | Valor |
| --- | --- |
| Modelo | DeepSeek V4-Flash 0423, pelo OpenRouter, fixado na DeepInfra (fp8) |
| Raciocínio | alto |
| Temperatura | 0 |
| Saída por chamada | até 131.072 tokens |
| Tentativas por ocorrência | até 5 |
| Chamadas ao modelo por tentativa | até 20 |
| Ferramentas | `read_function`, `read_lines`, `list_symbols`, `find_references`, `find_definition`, `related_tests` |
| Prompt | em inglês: critério do DPy, técnica, regras e um exemplo resolvido |
| Resposta | `plan`, `edits` e `justification` |

O modelo é configurado no `.env` (veja o [.env.example](.env.example)):

| Variável | Conteúdo |
| --- | --- |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | provedor compatível com a API da OpenAI, chave e modelo |
| `LLM_PROVIDER` | provedor fixo no OpenRouter (ex.: `deepinfra/fp8`) |
| `LLM_REASONING_EFFORT` | esforço de raciocínio (ex.: `high`) |
| `LLM_MAX_TOKENS` | teto de saída por chamada, o mesmo nas duas condições do experimento |

## Tecnologias

- **Python 3.12** e **uv**
- **LangGraph** e **LangChain**: grafo de execução e agentes
- **OpenRouter** (API compatível com a da OpenAI): acesso ao LLM
- **FastAPI** e interface web (JavaScript nativo e Monaco)
- **DPy** (smells), **pytest** e **coverage** (testes), **jedi** (referências), **Radon** (métricas) e **git** (cópias de trabalho)
- **Docker** e **OpenCode** 1.19.5: execução do experimento e condição de comparação

## Instalação

Requisitos: [uv](https://docs.astral.sh/uv/) e git. Para o experimento, Docker.

```bash
uv sync                          # ambiente e dependências
cp .env.example .env             # preencha as variáveis do LLM
uv run scripts/install_dpy.py    # baixa o DPy para tools/DPy/
```

| Ferramenta | Para quê | Instalação |
| --- | --- | --- |
| [DPy](https://doi.org/10.5281/zenodo.14283946) | detectar os smells | `uv run scripts/install_dpy.py` (configuração em [config/dpy_config.json](config/dpy_config.json)) |
| [OpenCode](https://opencode.ai) | condição de comparação do experimento | já vem na imagem Docker |

### Requisitos do projeto a refatorar

- Ser um repositório git, sem mudanças sem commit nos arquivos `.py`: a execução parte do último commit.
- Ter um ambiente virtual (`.venv`) com as dependências do projeto e o pytest.
- Ter ao menos um teste relacionado ao arquivo que passe. Sem isso, não há como validar a refatoração, e o sistema para antes de chamar o modelo.

```bash
cd caminho/do/projeto
uv venv .venv && uv pip install --python .venv -e . pytest
```

## Execução

```bash
uv run smellhive caminho/do/repo pacote/modulo.py   # refatora um arquivo
uv run smellhive-api                                # API e interface em http://127.0.0.1:8000
```

O código refatorado fica no branch `refactor/<módulo>/run-<n>` do projeto, e os resultados, em
`runs/<projeto>/<módulo>/`.

### Testes do sistema

```bash
uv run pytest                            # testes do sistema
uv run pytest -m llm -s                  # testes que chamam o LLM do .env (gastam créditos)
docker compose run --rm app pytest -q    # os mesmos testes em Linux, no contêiner
```

## Experimento

Compara o sistema com o OpenCode, um agente de código genérico, em 250 ocorrências de 12
projetos, com 3 execuções de cada. Roda no Docker, com os projetos no volume `/projects`
(cada um com o seu `.venv`) e as ocorrências em [dataset/dataset.csv](dataset/dataset.csv).

```bash
docker compose build
docker compose run --rm -d --name experimento app smellhive-experiment run --projects-dir /projects
docker compose run --rm app smellhive-experiment run --status
docker compose run --rm app smellhive-experiment measure --projects-dir /projects
docker compose run --rm app smellhive-experiment analyze
```

| Subcomando | O que faz |
| --- | --- |
| `candidates`, `dataset`, `sample` | preparação: ordem dos projetos, ocorrências cobertas pelos testes e amostra |
| `model` | foto dos metadados do modelo e dos provedores no OpenRouter |
| `multiagent`, `opencode` | as duas condições em um projeto, até 3 execuções completas por arquivo |
| `run` | as duas condições em todos os projetos, um de cada vez; rodar de novo continua de onde parou |
| `measure`, `analyze` | métricas de cada execução e resultados |

Os resultados ficam em `runs/experimento/`, e o andamento, em `runs/experimento/log/`.

### Reprodutibilidade

- **Sorteios com semente fixa (42):** a ordem dos projetos e a amostra de ocorrências. A amostra
  saiu de três sorteios, porque alguns projetos foram trocados antes do experimento pela duração
  ou pelos requisitos dos testes. Os registros estão em `runs/experimento/log/`, e a amostra final
  é a da coluna `sampled` do `dataset.csv`.
- **Versões fixas:** dependências no `uv.lock`; DPy 0.0.7 e OpenCode 1.19.5 na imagem Docker;
  modelo com data (DeepSeek V4-Flash 0423), num provedor fixo.
- **Foto do modelo e dos provedores** no início do experimento: `runs/experimento/modelo.json`.
- **Ponto de partida:** o commit de cada projeto está no `dataset.csv`, e toda execução parte dele.
- **Dados publicados:** resumos, tentativas, diffs e sessões do OpenCode de cada execução estão
  em `runs/experimento/`, neste repositório. O código final de cada execução fica nos branches
  `refactor/…` e `opencode/…` dos projetos.
- **Nome antigo:** no experimento, o sistema se chamava `py-smell-agents`. O nome mudou para
  SmellHive para evitar confusão com o PySmell, detector de *code smells* em Python de Chen et
  al. (2016). O nome antigo aparece nos registros, como nos caminhos `/tmp/py-smell-*` dos logs
  e no autor dos commits das refatorações.

## Métricas

Uma ocorrência é **resolvida** numa execução quando **Sintaxe ∧ Testes ∧ SmellRemovido**.
Com *n* = 3 execuções por ocorrência e *c* execuções com sucesso:

| Métrica | O que mede | Referência |
| --- | --- | --- |
| pass@1 | taxa média de sucesso por execução | Chen et al. (2021); Cordeiro et al. (2026) |
| pass@k | chance de ao menos uma de *k* execuções resolver: 1 − C(*n* − *c*, *k*) / C(*n*, *k*) | Chen et al. (2021); Cordeiro et al. (2026) |
| Consistency | proporção de ocorrências resolvidas em todas as execuções | Midolo et al. (2026) |
| Redução de smells (SRR) | quanto os smells dos arquivos alterados diminuíram, em relação às ocorrências-alvo; smells novos contam contra: (*A*<sub>antes</sub> − *A*<sub>depois</sub>) / *T* × 100 | adaptada de Cordeiro et al. (2026) |

No SRR, *A* é o número de smells nos arquivos alterados, e *T*, o número de ocorrências-alvo.
O SRR original divide pelo total de smells antes da refatoração (*A*<sub>antes</sub>). Aqui
isso não funciona, porque cada condição recebe só as ocorrências sorteadas, que são uma parte
dos smells de cada arquivo. Dividindo pelo total, o SRR mediria a fração sorteada em cada
arquivo, e não o desempenho da condição: remover todas as ocorrências-alvo de um arquivo com
muitos outros smells daria um SRR baixo. E, como o sorteio faz essa fração variar entre
arquivos e projetos, as comparações ficariam distorcidas. Por isso a divisão é pelo número de
ocorrências-alvo. O numerador continua contando todos os smells dos arquivos, então os smells
que a refatoração cria reduzem o SRR.

## Estrutura do projeto

```
config/                    configuração do DPy e testes instáveis
dataset/                   candidatos e ocorrências sorteadas (semente 42)
docs/diagramas/            diagramas do sistema
runs/experimento/          dados do experimento
  branches/                bundles git das refatorações
  log/                     logs da execução e da medição
  multiagente/             saídas de cada execução do sistema
  opencode/                saídas de cada execução do OpenCode
  raw/                     CSVs medidos por projeto
  results/                 tabelas da análise
scripts/                   instalação do DPy
src/smellhive/             código do sistema
  agents/                  11 agentes, um por tipo de smell, e os prompts
  analysis/                detecção dos smells (DPy) e estrutura do código (AST)
  api/                     API (FastAPI) e interface web
  experiment/              scripts do experimento: amostra, execuções, medição e análise
  transformation/          aplicação, validação e reversão das refatorações
  graph.py                 grafo de execução (LangGraph)
  occurrence_lifecycle.py  ciclo de vida da ocorrência
  refactor_supervisor.py   escolha do agente de cada ocorrência
  workspace_manager.py     cópia de trabalho (git worktree)
tests/                     testes do sistema e fixtures
compose.yaml, Dockerfile   contêiner do sistema e do experimento
langgraph.json             grafo para o LangGraph Studio
pyproject.toml, uv.lock    pacote e dependências
```

## Referências

- Boloori, A.; Sharma, T. (2024). *DPy*. Zenodo. [doi:10.5281/zenodo.14283946](https://doi.org/10.5281/zenodo.14283946)
- Chen, M. et al. (2021). *Evaluating Large Language Models Trained on Code*. [arXiv:2107.03374](https://arxiv.org/abs/2107.03374)
- Cordeiro, Noei e Zou (2026). *An Empirical Study on the Code Refactoring Capability of LLMs*. ACM TOSEM. [doi:10.1145/3801158](https://doi.org/10.1145/3801158)
- Fowler, M. (1999). *Refactoring: Improving the Design of Existing Code*. Addison-Wesley.
- Fowler, M. (2018). *Refactoring: Improving the Design of Existing Code*. 2. ed. Addison-Wesley. Catálogo: [refactoring.com/catalog](https://refactoring.com/catalog/)
- Midolo, A.; Tramontana, E.; Di Penta, M. (2026). *From Human to Machine Refactoring: Assessing GPT-4's Impact on Python Class Quality and Readability*. FORGE '26. [doi:10.1145/3793655.3793733](https://doi.org/10.1145/3793655.3793733)
- Moisset, D. F. (2020). *PEP 636 – Structural Pattern Matching: Tutorial*. [peps.python.org/pep-0636](https://peps.python.org/pep-0636/)
- Peters, T. (2004). *PEP 20 – The Zen of Python*. [peps.python.org/pep-0020](https://peps.python.org/pep-0020/)
- van Rossum, G.; Warsaw, B.; Coghlan, A. (2001). *PEP 8 – Style Guide for Python Code*. [peps.python.org/pep-0008](https://peps.python.org/pep-0008/)

## Autor e licença

Daniel Fernandes. Este repositório faz parte do Trabalho de Conclusão de Curso do autor em
Engenharia de Software na Universidade Federal do Ceará (UFC).

Licença: [MIT](LICENSE).
