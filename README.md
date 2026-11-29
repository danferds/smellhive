# SmellHive

Sistema multiagente que refatora *code smells* em Python. O [DPy](https://doi.org/10.5281/zenodo.14283946)
detecta os smells de um arquivo, e cada ocorrência vai para um agente especializado no tipo
dela, que usa um LLM para propor a refatoração. A refatoração só é aceita se o código compila,
os testes continuam passando e o smell deixa de ser detectado.

## Como funciona

### Arquitetura

![Arquitetura do SmellHive](docs/diagramas/arquitetura.png)

- **Análise:** o SmellDetector (DPy) lista as ocorrências, e o StructuralAnalyzer (AST) extrai
  as classes, as funções, os módulos que importam o arquivo e os testes relacionados.
- **RefactorSupervisor:** entrega as ocorrências, uma de cada vez, ao agente do tipo delas.
  Long method e Complex method ficam por último, porque a extração de métodos desloca o código
  das outras ocorrências.
- **Agentes:** 11, um por tipo de smell. Consultam o código com as CodeContextTools (AST e jedi)
  e geram a refatoração com o LLM.
- **Transformação:** aplica as edições, valida o resultado e desfaz as tentativas que falham.
  Tudo ocorre numa cópia do repositório (`git worktree`), sem alterar o projeto original.

### Refatoração de uma ocorrência

![Ciclo de vida de uma ocorrência](docs/diagramas/ciclo_de_vida_ocorrencia.png)

1. **Baseline:** os testes relacionados rodam antes da primeira tentativa, e o sistema registra
   quais passam.
2. **Raciocinando:** o agente consulta o código, com até 20 chamadas ao LLM, e devolve as edições.
3. **Validando:** a tentativa é aceita se **Sintaxe ∧ SmellRemovido ∧ Testes**. O smell conta
   como removido se o DPy não aponta mais a ocorrência e o arquivo tem menos smells do tipo. Os
   testes que passavam devem continuar passando, sem remoção de testes ou asserções.
4. **Restaurando:** se a tentativa falha, o código é restaurado e o agente tenta de novo com o
   erro, até 5 vezes. Depois disso, a refatoração é revertida e a ocorrência fica **NãoResolvida**.
5. **Ignorada:** a ocorrência removida pela refatoração de outra não é processada e conta como
   resolvida.

## Agentes

| Agente | Smell¹ | Descrição | Técnica de refatoração | Referências |
| --- | --- | --- | --- | --- |
| ComplexConditionalAgent | Complex conditional | Comando condicional complexo | Decompose Conditional | Fowler (2018) |
| ComplexMethodAgent | Complex method | Método com alta complexidade ciclomática | Extract Method | Fowler (2018) |
| EmptyCatchAgent | Empty catch block | Bloco de tratamento de exceção vazio | Registro do erro em log (`logging`) ou `contextlib.suppress` | documentação do `logging` e do `contextlib` |
| LongIdentifierAgent | Long identifier | Identificador excessivamente longo | Rename | Fowler (2018) |
| LongLambdaAgent | Long Lambda Function | Função `lambda` longa | Extract Function, com uma função nomeada | Fowler (2018); Chen et al. (2016) |
| LongMessageChainAgent | Long message chain | Cadeia longa de acessos a atributos de um objeto | Hide Delegate ou Extract Variable | Fowler (2018) |
| LongMethodAgent | Long method | Método excessivamente longo | Extract Method | Fowler (2018) |
| LongParameterAgent | Long parameter list | Método com longa lista de parâmetros | Introduce Parameter Object ou Preserve Whole Object | Fowler (2018) |
| LongStatementAgent | Long statement | Comando excessivamente longo | Extract Variable | Fowler (2018) |
| MagicNumberAgent | Magic number | Número sem explicação usado em uma expressão | Replace Magic Number with Symbolic Constant | Fowler (1999) |
| MissingDefaultAgent | Missing default | Comando `match` sem caso padrão | Inclusão de um `case _` explícito | PEP 636 |

¹ Tipos de smell detectados pelo DPy (Boloori e Sharma, 2025).

### Configuração dos agentes

Os agentes compartilham a mesma implementação e diferem apenas no prompt de sistema.

| Parâmetro | Valor |
| --- | --- |
| Modelo | DeepSeek V4-Flash 0423, pelo OpenRouter, fixado na DeepInfra (fp8) |
| Raciocínio | alto |
| Temperatura | 0 |
| Saída por chamada | até 131.072 tokens |
| Tentativas por ocorrência | até 5 |
| Chamadas ao modelo por tentativa | até 20 |
| Ferramentas (somente leitura) | `read_function`, `read_lines`, `list_symbols`, `find_references`, `find_definition`, `related_tests` |
| Prompt | em inglês: papel de especialista, critério do DPy, técnica, restrições e um exemplo resolvido |
| Resposta | `plan`, `edits` e `justification` (mensagem do commit) |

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

Questões de pesquisa:

- **QP1:** O SmellHive refatora code smells de forma correta e consistente?
- **QP2:** O SmellHive reduz code smells sem prejudicar a qualidade estrutural do código?
- **QP3:** A arquitetura multiagente produz refatorações de maior qualidade que uma abordagem
  single-agent?

Na QP3, o SmellHive é comparado com o OpenCode 1.19.5, um agente de codificação single-agent,
com o mesmo modelo, a mesma tarefa e os mesmos critérios de sucesso. Cada uma das 250 ocorrências
foi refatorada três vezes em cada condição.

### Projetos e ocorrências

Os candidatos são 252 repositórios Python do GitHub, com licença MIT ou Apache 2.0, ao menos 50
estrelas e 50 forks, alguma issue ou pull request aberta e um commit nos seis meses anteriores à
mineração. Em ordem sorteada, cada um foi instalado e excluído se não instalasse, se o ambiente
passasse de 3 GB, se nenhum teste relacionado passasse, se não tivesse ocorrências cobertas pelos
testes, se os testes levassem mais de 1 h, se algum arquivo sorteado passasse de 30 min estimados
ou se o domínio já estivesse representado. Ficaram 12 projetos de 10 domínios, com 6.887
ocorrências cobertas, das quais 250 foram sorteadas com cotas aproximadamente iguais por tipo.

| Projeto | Domínio | KLOC | Arquivos | Ocorrências |
| --- | --- | ---: | ---: | ---: |
| agentscope | IA e aprendizado de máquina | 59,1 | 30 | 38 |
| bot | Bots e comunidades | 19,4 | 13 | 21 |
| chai-lab | Biologia e saúde | 10,2 | 14 | 21 |
| dashboard-api-python | Redes e comunicação | 50,1 | 10 | 26 |
| django-health-check | Desenvolvimento web | 1,3 | 6 | 11 |
| EvoScientist | IA e aprendizado de máquina | 54,4 | 15 | 18 |
| fabric-cli | Dados e visualização | 18,8 | 20 | 26 |
| ha-bambulab | Automação residencial e IoT | 10,0 | 5 | 14 |
| magic-wormhole | Redes e comunicação | 9,3 | 13 | 20 |
| Panoptic | Segurança | 2,0 | 9 | 19 |
| testfixtures | Ferramentas de desenvolvimento | 4,0 | 12 | 22 |
| ytmusicapi | Mídia e gráficos | 4,0 | 8 | 14 |
| **Total** | | **242,5** | **155** | **250** |

### Como executar

Roda no Docker, com os projetos no volume `/projects` (cada um com o seu `.venv`) e as
ocorrências em [dataset/dataset.csv](dataset/dataset.csv).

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

### Pacote de replicação

| Conteúdo | Onde |
| --- | --- |
| Código do SmellHive e do experimento | [src/smellhive/](src/smellhive/) |
| Projetos candidatos | [dataset/candidates.csv](dataset/candidates.csv) |
| Ocorrências cobertas e amostra (coluna `sampled`) | [dataset/dataset.csv](dataset/dataset.csv) |
| Logs | `runs/experiment/log/` |
| Saídas de cada execução | `runs/experiment/multiagent/` e `runs/experiment/opencode/` |
| Código final de cada execução (bundles git) | `runs/experiment/branches/` |
| Dados brutos | `runs/experiment/raw/` |
| Resultados | `runs/experiment/results/` |

### Reprodutibilidade

- **Semente 42** na ordem dos projetos e nos sorteios. A amostra saiu de três sorteios, porque
  cinco projetos foram substituídos depois do primeiro.
- **Versões fixas:** dependências no `uv.lock`, DPy 0.0.7 e OpenCode 1.19.5 na imagem Docker e
  modelo com data num provedor fixo. A foto do modelo está em `runs/experiment/modelo.json`.
- **Ponto de partida:** o commit de cada projeto está no `dataset.csv`.
- **Nome antigo:** no experimento, o sistema se chamava `py-smell-agents`, nome trocado para
  evitar confusão com o PySmell (Chen et al., 2016). Ele aparece nos registros, como nos caminhos
  `/tmp/py-smell-*` dos logs e no autor dos commits das refatorações. Os logs também citam os
  nomes antigos das pastas, `runs/experimento` e `multiagente`.

## Métricas

Uma ocorrência é **resolvida** numa execução quando **Sintaxe ∧ Testes ∧ SmellRemovido**.

| QP | Métrica | O que mede | Referências |
| --- | --- | --- | --- |
| 1 | pass@1 | proporção de execuções bem-sucedidas | Du et al. (2024); Cordeiro et al. (2026); Oueslati et al. (2026); Midolo et al. (2026) |
| 1 | pass@3 | proporção de ocorrências resolvidas em ao menos uma das três execuções | Cordeiro et al. (2026); Oueslati et al. (2026) |
| 1 | Consistency | proporção de ocorrências resolvidas nas três execuções | Midolo et al. (2026) |
| 2 | Estruturais | complexidade ciclomática média, tamanho médio das funções, linhas de código e Volume, Dificuldade e Esforço de Halstead | Pucho et al. (2025); Midolo et al. (2026) |
| 2 | SRR | (*A*<sub>antes</sub> − *A*<sub>depois</sub>) / *T* × 100 | adaptada de Cordeiro et al. (2026) |

A QP3 compara as duas condições nessas métricas. As estruturais são medidas com o Radon e o
módulo `ast`, antes e depois da refatoração, com o depois pela média das três execuções.

Na SRR, *A* é o número de smells dos arquivos medidos e *T*, o número de ocorrências-alvo. A
original divide pelo total de smells antes da refatoração. Aqui a divisão é por *T*, para que os
smells fora da tarefa não diluam a taxa.

Testes estatísticos (α = 0,05): Wilcoxon pareado, McNemar exato para pass@3 e Consistency, δ de
Cliff com os limiares de Romano et al. (2006) e correção de Holm.

## Resultados

| Métrica | SmellHive | OpenCode | *p* | δ de Cliff |
| --- | ---: | ---: | ---: | --- |
| pass@1 | 93,7% | 71,1% | < 0,001 | 0,34 (médio) |
| pass@3 | 96,4% | 83,6% | < 0,001 | 0,13 (desprezível) |
| Consistency | 90,4% | 57,6% | < 0,001 | 0,33 (pequeno) |
| SRR média | 87,6% | 72,4% | 0,033 | 0,17 (pequeno) |

- **QP1:** as falhas do SmellHive se concentraram em Long parameter list e Long identifier.
- **QP2:** a complexidade ciclomática média caiu de 5,32 para 4,78, e as linhas de código
  cresceram 5,9 por arquivo em média. A SRR teve mediana de 100%.
- **QP3:** as métricas estruturais não diferiram entre as condições. Quando falhou, o SmellHive
  reverteu as alterações, enquanto o OpenCode as manteve.

| QP | Tabelas em `runs/experiment/results/` |
| --- | --- |
| 1 | `rq1_success.csv`, `rq1_indirect_success.csv` |
| 2 | `rq2_metrics.csv`, `rq2_srr.csv`, `rq2_srr_by_type.csv` |
| 3 | `rq3_success.csv`, `rq3_quality.csv`, `rq3_srr.csv`, `rq3_srr_by_type.csv` |

## Estrutura do projeto

```
config/                    configuração do DPy e testes instáveis
dataset/                   candidatos e ocorrências cobertas, com a amostra
docs/diagramas/            diagramas do sistema e do experimento
runs/experiment/           dados do experimento
  branches/                bundles git das refatorações
  log/                     logs
  multiagent/              saídas de cada execução do sistema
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
  refactor_supervisor.py   ordem das ocorrências e agente de cada uma
  workspace_manager.py     cópia de trabalho (git worktree)
tests/                     testes do sistema e fixtures
compose.yaml, Dockerfile   contêiner do sistema e do experimento
langgraph.json             grafo para o LangGraph Studio
pyproject.toml, uv.lock    pacote e dependências
```

## Referências

- Boloori, A.; Sharma, T. (2025). *DPy: Code Smells Detection Tool for Python*. MSR 2025. [doi:10.1109/MSR66628.2025.00119](https://doi.org/10.1109/MSR66628.2025.00119)
- Chen, Z.; Chen, L.; Ma, W.; Xu, B. (2016). *Detecting Code Smells in Python Programs*. SATE 2016. [doi:10.1109/SATE.2016.10](https://doi.org/10.1109/SATE.2016.10)
- Cordeiro, J.; Noei, S.; Zou, Y. (2026). *An Empirical Study on the Code Refactoring Capability of Large Language Models*. ACM TOSEM. [doi:10.1145/3801158](https://doi.org/10.1145/3801158)
- Du, X. et al. (2024). *Evaluating Large Language Models in Class-Level Code Generation*. ICSE '24. [doi:10.1145/3597503.3639219](https://doi.org/10.1145/3597503.3639219)
- Fowler, M. (1999). *Refactoring: Improving the Design of Existing Code*. Addison-Wesley.
- Fowler, M. (2018). *Refactoring: Improving the Design of Existing Code*. 2. ed. Addison-Wesley. Catálogo: [refactoring.com/catalog](https://refactoring.com/catalog/)
- Midolo, A.; Tramontana, E.; Di Penta, M. (2026). *From Human to Machine Refactoring: Assessing GPT-4's Impact on Python Class Quality and Readability*. FORGE '26. [doi:10.1145/3793655.3793733](https://doi.org/10.1145/3793655.3793733)
- Moisset, D. F. (2020). *PEP 636 – Structural Pattern Matching: Tutorial*. [peps.python.org/pep-0636](https://peps.python.org/pep-0636/)
- Oueslati, K.; Lamothe, M.; Khomh, F. (2026). *RefAgent: A Multi-Agent LLM-Based Framework for Automatic Software Refactoring*. ICSE '26. [doi:10.1145/3744916.3773153](https://doi.org/10.1145/3744916.3773153)
- Pucho, A.; Ferreira, A.; Cirilo, E.; Cafeo, B. (2025). *Refactoring Python Code with LLM-Based Multi-Agent Systems: An Empirical Study in ML Software Projects*. SBES 2025. [doi:10.5753/sbes.2025.11033](https://doi.org/10.5753/sbes.2025.11033)
- Python Software Foundation. *contextlib*. [docs.python.org/3/library/contextlib.html](https://docs.python.org/3/library/contextlib.html)
- Python Software Foundation. *logging*. [docs.python.org/3/library/logging.html](https://docs.python.org/3/library/logging.html)
- Romano, J. et al. (2006). *Appropriate Statistics for Ordinal Level Data: Should We Really Be Using t-test and Cohen's d for Evaluating Group Differences on the NSSE and Other Surveys?* Annual Meeting of the Florida Association of Institutional Research.

## Autor e licença

Daniel Fernandes. Este repositório faz parte do Trabalho de Conclusão de Curso do autor em
Engenharia de Software na Universidade Federal do Ceará (UFC).

Licença: [MIT](LICENSE).
