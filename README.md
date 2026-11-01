# py-smell-agents

Sistema multiagente com [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview)
para refatoração de code smells em Python.

## Requisitos

- [uv](https://docs.astral.sh/uv/) (instala o Python 3.12 automaticamente, se necessário)

## Configuração

```bash
uv sync                  # cria .venv e instala dependências
cp .env.example .env     # depois preencha LLM_BASE_URL, LLM_API_KEY e LLM_MODEL
```

O LLM é acessado por uma API compatível com a da OpenAI, então qualquer provedor
de modelos open source (OpenRouter, Together, Groq, DeepInfra, Hugging Face...)
funciona trocando só o `.env`. Veja [src/py_smell_agents/config.py](src/py_smell_agents/config.py).

## Detecção de code smells (DPy)

Os smells são identificados com o [DPy](https://doi.org/10.5281/zenodo.14283946)
(Boloori e Sharma, 2024), considerando apenas os **implementation smells**:
Complex conditional, Complex method, Empty catch block, Long identifier,
Long lambda function, Long message chain, Long method, Long parameter list,
Long statement, Magic number e Missing default.

```bash
uv run scripts/install_dpy.py   # baixa o executável para tools/DPy/ (~108 MB)
```

A configuração ([config/dpy_config.json](config/dpy_config.json)) desativa os
design smells e mantém os limiares padrão da ferramenta. Uso no código:

```python
from py_smell_agents.analysis.smell_detector import detect_smells

smells = detect_smells("caminho/para/arquivo_ou_diretorio")
```

O nó SmellDetector roda o DPy só no arquivo alvo, atribui um `occurrence_id` a
cada ocorrência (`smell_type:function_name:line`; em Magic number, o número entra
no final, e um sufixo `#n` desempata repetições) e grava o
`smells_detected_run-<n>.json` da execução (ver [Resultados](#resultados-de-cada-execução)).

Pontos cegos observados no DPy (ameaça à validade: uma reescrita pode fazer o
smell "sumir" sem refatoração real; o SmellRemovido usa só o DPy, e os diffs
permitem inspecionar uma amostra):

- Long message chain só em atribuições direto no corpo da função
  (`x = a.b.c.d.e`); não em `return`, laços ou `if`.
- Complex conditional só em `if`/`while`; não em `return cond` nem em ternários.
- Empty catch block só com `pass`; `...` ou `None` no `except` passam.
- Long identifier não aponta parâmetros nem variáveis de laço.

## Estrutura do código e ferramentas dos agentes

O StructuralAnalyzer ([structural_analyzer.py](src/py_smell_agents/analysis/structural_analyzer.py)) usa `ast`
para levantar as classes, funções (assinatura, linhas e chamadas) e imports do
arquivo alvo, quem o importa e os testes relacionados.

As CodeContextTools ([context_tools.py](src/py_smell_agents/context_tools.py))
são as ferramentas de leitura que os agentes podem chamar: `read_function`,
`read_lines`, `list_symbols`, `find_references` (referências com o
[jedi](https://jedi.readthedocs.io/)) e `related_tests`. Só acessam arquivos
dentro do repositório; erros voltam como texto para o agente.

```python
from py_smell_agents.analysis.structural_analyzer import analyze_structure
from py_smell_agents.context_tools import make_context_tools

structure = analyze_structure(repo, "pacote/modulo.py")
tools = make_context_tools(repo)  # lista de tools do LangChain
```

## Verificação dos testes (pytest)

Após a refatoração de cada ocorrência de smell, o pytest roda apenas nos testes
relacionados aos arquivos modificados (que os importam, ou seguem a convenção
`test_<modulo>.py`). O resultado é comparado com uma execução anterior à
refatoração, para não atribuir a ela falhas que já existiam:

```python
from py_smell_agents.project_index import find_related_tests
from py_smell_agents.transformation.targeted_test_runner import broken_tests, run_tests

tests = find_related_tests(projeto, arquivos_modificados)
antes = run_tests(projeto, tests, python=python_do_projeto)
# ... refatoração ...
depois = run_tests(projeto, tests, python=python_do_projeto)
quebrados = broken_tests(antes, depois)  # passavam antes e não passam depois
```

## Transformação e validação

Cada execução trabalha num `git worktree` temporário criado a partir do commit
atual do projeto alvo, num branch próprio `refactor/<módulo>/run-<n>`
([workspace_manager.py](src/py_smell_agents/workspace_manager.py)). Cada
ocorrência resolvida vira um commit nesse branch. No fim, o worktree é removido
e o branch fica no repositório; o checkout do usuário não é alterado, então
toda execução parte do mesmo código. Para medir o arquivo refatorado:

```bash
git checkout refactor/orders.service/run-1   # código refatorado na pasta
git checkout -                               # volta ao original
```

Uma tentativa de refatoração passa por:

1. **ApplyRefactoring** ([apply_refactoring.py](src/py_smell_agents/transformation/apply_refactoring.py)):
   troca cada `old_code` por `new_code`. O trecho precisa ser único (no arquivo
   alvo, vale o que estiver na função da ocorrência); diferenças de indentação
   são toleradas. Se uma edição falhar, nada é gravado (`snippet_not_found`).
   Edições em arquivos de teste são recusadas (`tests_weakened`) se removerem
   testes ou asserções, adicionarem skip/xfail ou mudarem valores literais
   ([edit_guard.py](src/py_smell_agents/transformation/edit_guard.py)).
2. **Validação** ([validation.py](src/py_smell_agents/transformation/validation.py)):
   Sintaxe (compilador do Python) ∧ SmellRemovido (DPy de novo no arquivo
   alvo, reconhecendo a ocorrência sem usar a linha) ∧ Testes (nenhum teste que
   passava antes deixa de passar).
3. **Sucesso:** commit no worktree e diff. **Falha:** RevertRefactoring
   ([revert_refactoring.py](src/py_smell_agents/transformation/revert_refactoring.py))
   volta ao último commit.

## Ciclo de vida da ocorrência

[occurrence_lifecycle.py](src/py_smell_agents/occurrence_lifecycle.py) é um
subgrafo LangGraph com os estados do diagrama: Baseline → Raciocinando →
Aplicando → Validando → Resolvida; numa falha, Restaurando → Raciocinando (até 5
tentativas, com a tentativa anterior e o erro) e, por fim, Revertendo →
NaoResolvida. O agente segue o contrato de
[agents/base.py](src/py_smell_agents/agents/base.py): recebe um `AgentRequest` e
devolve um `RefactoringOutput` com os tokens gastos.

## Resultados de cada execução

Cada execução grava em `runs/<projeto>/<módulo>/`
([run_output.py](src/py_smell_agents/run_output.py)), com o mesmo número do
branch `refactor/<módulo>/run-<n>`:

```
runs/loja-api/orders.service/
  smells_detected_run-1.json        # ocorrências detectadas no início
  occurrence_outcomes_run-1.jsonl   # uma linha por ocorrência
  diffs_run-1/<occurrence_id>.patch # diff de cada ocorrência resolvida
```

O `run_id` dentro dos JSONs é `<projeto>/<módulo>/run-<n>`. Se um branch for
apagado e o número reutilizado, os resultados antigos com esse número são
substituídos.

## Comandos

```bash
uv run py-smell-agents   # executa o grafo
uv run pytest            # testes
uv run ruff check .      # lint
uv run ruff format .     # formatação
uv run langgraph dev     # servidor local + LangGraph Studio
```

## Estrutura

```
src/py_smell_agents/
  config.py           # LLM Provider (lê o .env)
  context_tools.py    # CodeContextTools (leitura de código e referências com jedi)
  contracts.py        # ocorrência, RefactoringOutput, registro do occurrence_outcomes.jsonl
  graph.py            # grafo principal (registrado em langgraph.json)
  occurrence_lifecycle.py # ciclo de vida da ocorrência (subgrafo LangGraph)
  run_output.py       # resultados de cada execução em runs/
  project_index.py    # grafo de imports e testes relacionados a um arquivo
  agents/             # agentes especializados
    base.py                 # contrato comum dos agentes
  analysis/           # nós de análise
    structural_analyzer.py  # StructuralAnalyzer (estrutura do arquivo alvo com ast)
    smell_detector.py       # SmellDetector (implementation smells com o DPy)
  workspace_manager.py # WorkspaceManager (git worktree e branch por execução)
  transformation/     # nós de transformação
    apply_refactoring.py    # ApplyRefactoring
    edit_guard.py           # recusa edições que enfraquecem os testes
    validation.py           # SyntaxCheck e combinação dos três critérios
    smell_recheck.py        # SmellRecheck (DPy depois da refatoração)
    targeted_test_runner.py # TargetedTestRunner (pytest nos testes afetados)
    revert_refactoring.py   # RevertRefactoring
config/       # configuração do DPy
scripts/      # instalação do DPy
tests/
  fixtures/smelly_project/ # projeto de exemplo com os 11 smells e testes
```
