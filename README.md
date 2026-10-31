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
from py_smell_agents.detector import detect_smells

smells = detect_smells("caminho/para/arquivo_ou_diretorio")
```

O nó SmellDetector roda o DPy só no arquivo alvo, atribui um `occurrence_id` a
cada ocorrência (`smell_type:function_name:line`; em Magic number, o número entra
no final, e um sufixo `#n` desempata repetições) e grava o `smells_detected.json`:

```python
from py_smell_agents.detector import run_smell_detector

report = run_smell_detector(repo, "pacote/modulo.py", "runs/<run_id>")
```

Limitação observada: o DPy só aponta Long message chain em atribuições feitas
direto no corpo da função (`x = a.b.c.d.e`); cadeias em `return`, laços ou `if`
não são detectadas.

## Verificação dos testes (pytest)

Após a refatoração de cada ocorrência de smell, o pytest roda apenas nos testes
relacionados aos arquivos modificados (que os importam, ou seguem a convenção
`test_<modulo>.py`). O resultado é comparado com uma execução anterior à
refatoração, para não atribuir a ela falhas que já existiam:

```python
from py_smell_agents.test_runner import broken_tests, find_related_tests, run_tests

tests = find_related_tests(projeto, arquivos_modificados)
antes = run_tests(projeto, tests, python=python_do_projeto)
# ... refatoração ...
depois = run_tests(projeto, tests, python=python_do_projeto)
quebrados = broken_tests(antes, depois)  # passavam antes e não passam depois
```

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
  config.py   # fábrica do LLM (lê o .env)
  contracts.py # ocorrência, RefactoringOutput, registro do occurrence_outcomes.jsonl
  detector.py # detecção de implementation smells com o DPy (nó SmellDetector)
  graph.py    # grafo principal (registrado em langgraph.json)
  test_runner.py # pytest nos testes afetados pela refatoração
config/       # configuração do DPy
scripts/      # instalação do DPy
tests/
  fixtures/smelly_project/ # projeto de exemplo com os 11 smells e testes
```
