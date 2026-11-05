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
`LLM_REASONING_EFFORT` (opcional) define o esforço de raciocínio dos modelos que
aceitam esse parâmetro. `LLM_MAX_TOKENS` (opcional, padrão 16384) limita cada
resposta do modelo: corta gerações que não terminam e reduz o saldo que provedores
como o OpenRouter reservam por chamada. Erros temporários do provedor (limite de
taxa, 5xx) são repetidos com espera crescente.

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

Critérios do DPy verificados com arquivos de teste (eles estão nos prompts dos
agentes): Long statement e Long Lambda Function medem o código normalizado, então
quebrar linhas não muda a contagem; Long message chain aponta cadeias a partir de
4 nomes (sem contar `self`); Empty catch block também aponta um `except` só com
`return`, com ou sem valor; Long method não conta linhas em branco nem
comentários; na complexidade, funções aninhadas contam para a função externa.

Pontos cegos observados no DPy (ameaça à validade: uma reescrita pode fazer o
smell "sumir" sem refatoração real; o SmellRemovido usa só o DPy, e os diffs
permitem inspecionar uma amostra). Os prompts não os mencionam, e as regras de
cada agente proíbem os atalhos correspondentes:

- Long message chain só em atribuições e chamadas soltas direto no corpo da
  função (`x = a.b.c.d`, `print(a.b.c.d)`); não em `return`, laços, `if`,
  listas ou operações.
- Complex conditional só em `if`/`elif`/`while`; não em `return cond`,
  ternários, atribuições, `assert` nem compreensões.
- Empty catch block só com `pass` ou um `return`; `...`, `None`, `continue`,
  `break` ou uma atribuição passam.
- Complex method não conta um `if` cujo corpo tem `return`, nem ternários,
  compreensões e `and`/`or` fora das condições.
- Long statement: em `if`/`for`/`while`, mede só a linha do cabeçalho (quebrar
  a linha esconde o smell); nos outros comandos, o código inteiro.
- Long parameter list não conta parâmetros keyword-only, positional-only,
  `*args` e `**kwargs` (conta `cls`, não `self`).
- Missing default aceita qualquer `case _` na função, mesmo em outro `match` ou
  com guarda (`case _ if ...`).
- Long identifier não aponta parâmetros, variáveis de laço, de compreensão, de
  `with`/`except ... as`, de desempacotamento nem apelidos de import.

## Estrutura do código e ferramentas dos agentes

O StructuralAnalyzer ([structural_analyzer.py](src/py_smell_agents/analysis/structural_analyzer.py)) usa `ast`
para levantar as classes, funções (assinatura, linhas e chamadas) e imports do
arquivo alvo, quem o importa e os testes relacionados.

As CodeContextTools ([context_tools.py](src/py_smell_agents/context_tools.py))
são as ferramentas de leitura que os agentes podem chamar: `read_function`,
`read_lines`, `list_symbols`, `find_references` (referências com o
[jedi](https://jedi.readthedocs.io/)), `find_definition` (onde uma classe ou
função está definida no projeto, também com o jedi) e `related_tests`. Só
acessam arquivos dentro do repositório (fora de `.venv` e afins); erros voltam
como texto para o agente. Se o nome pedido ao `find_references` existe em
vários escopos (um parâmetro de várias funções, por exemplo) e a linha não foi
informada, a ferramenta lista os escopos e pede a linha. Um valor no lugar do
nome (`find_references(name='35.0')`) é recusado com a explicação de que as
ferramentas procuram identificadores. E uma chamada idêntica a uma anterior da
mesma tentativa não roda de novo: o agente recebe um aviso para usar o
resultado que já tem, em vez de entrar em laço.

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

Os testes rodam com o Python do projeto alvo (`python_do_projeto`), que precisa
ter as dependências dele e o pytest. O ambiente dos testes não recebe as chaves
de API (`LLM_*`, `OPENAI_*`, `LANGSMITH_*`, `LANGCHAIN_*`), e o código da cópia
de trabalho (a raiz e o `src/` dela) vem antes no caminho de importação: assim,
um projeto instalado em modo editável (`pip install -e .`) apontando para a
pasta original não faz os testes importarem o código sem a refatoração.

O pytest roda com `--continue-on-collection-errors`: um módulo de teste que não
importa (por exemplo, por falta de uma dependência) fica registrado como erro, e
os outros rodam normalmente. Sem isso, o pytest interromperia a sessão inteira.

Antes de chamar os agentes, a execução confere se ao menos um teste relacionado
ao arquivo alvo passa (`baseline_problem`, no nó `VerificandoTestes` do grafo).
Se nenhum passar, a execução para sem gastar tokens, e o `summary` fica
`incomplete` com a causa. Há três casos: não há testes relacionados; eles não
rodam (erro de import, geralmente o ambiente do projeto sem as dependências); ou
todos falham. Nesses casos, nenhum teste poderia "quebrar", e uma refatoração
errada seria aceita só pela sintaxe e pelo DPy. Se só parte dos módulos de teste
não roda, a execução segue, e esses módulos ficam em `uncollected_tests` no
`summary`. A interface mostra o mesmo aviso ao abrir o arquivo e desabilita o
botão Refatorar quando a execução seria bloqueada.

Para preparar um projeto alvo, crie um ambiente virtual na raiz dele e instale
as dependências e o pytest, por exemplo:

```bash
cd caminho/do/projeto
uv venv .venv
uv pip install --python .venv -e ".[test]"   # ou: -r requirements.txt pytest
.venv/Scripts/python -m pytest -q            # Linux/macOS: .venv/bin/python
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
   e números de linha copiados das listagens (`  32 | `) são tolerados. Se uma
   edição falhar, nada é gravado (`snippet_not_found`).
   Edições em arquivos de teste são recusadas (`tests_weakened`) se removerem
   testes ou asserções, adicionarem skip/xfail ou mudarem valores literais
   ([edit_guard.py](src/py_smell_agents/transformation/edit_guard.py)).
2. **Validação** ([validation.py](src/py_smell_agents/transformation/validation.py)):
   Sintaxe (compilador do Python) ∧ SmellRemovido (DPy de novo no arquivo
   alvo, reconhecendo a ocorrência sem usar a linha) ∧ Testes (nenhum teste que
   passava antes deixa de passar). O smell só conta como removido se o arquivo
   ficar com uma ocorrência a menos daquele tipo: tirar um número mágico de uma
   função e pô-lo numa função nova não remove o smell, e o agente é avisado de
   que o smell foi movido. Smells novos de outros tipos ficam registrados em
   `smells_introduced`, sem reprovar a tentativa.
3. **Sucesso:** commit no worktree e diff. **Falha:** RevertRefactoring
   ([revert_refactoring.py](src/py_smell_agents/transformation/revert_refactoring.py))
   volta ao último commit.

## Ciclo de vida da ocorrência

[occurrence_lifecycle.py](src/py_smell_agents/occurrence_lifecycle.py) é um
subgrafo LangGraph com os estados do diagrama: Baseline → Raciocinando →
Aplicando → Validando → Resolvida; numa falha, Restaurando → Raciocinando (até 5
tentativas, com a tentativa anterior, o erro e o histórico das falhas) e, por
fim, Revertendo → NaoResolvida. O agente segue o contrato de
[agents/base.py](src/py_smell_agents/agents/base.py): recebe um `AgentRequest` e
devolve um `AgentResponse` com o `RefactoringOutput`, os tokens gastos e as
ferramentas chamadas. Se não houver resposta válida, a tentativa falha em
Raciocinando com o motivo `no_output` e segue para Restaurando.

## Agentes

Cada agente é especializado em um smell e herda de `SmellAgent`
([smell_agent.py](src/py_smell_agents/agents/smell_agent.py)): um `create_agent`
do LangChain com as CodeContextTools e o `RefactoringOutput` como ferramenta de
saída (só exige tool calling do modelo). Cada tentativa pode fazer até 10
chamadas ao modelo. Uma resposta recusada pelo provedor (por exemplo, quando o
modelo não chama nenhuma ferramenta) é pedida de novo até 2 vezes dentro da
mesma tentativa. Respostas em texto, o limite de chamadas atingido ou recusas
que persistem contam como `no_output`. Alguns modelos, como o Qwen3-Coder-Next,
mandam o campo `edits` como texto JSON, às vezes com o `justification` dentro
dele; o `RefactoringOutput` converte esse texto de volta antes de validar, sem
mudar o conteúdo.

O system prompt ([prompts.py](src/py_smell_agents/agents/prompts.py)) é em
inglês e tem, nesta ordem:

1. o papel: o agente e o smell em que é especializado;
2. como o DPy detecta o smell (critério e limiar);
3. a técnica de refatoração;
4. as regras comuns (preservar o comportamento, não criar outros smells, não
   enfraquecer testes) e as regras do smell;
5. o contexto que o pedido traz e as ferramentas;
6. o formato da resposta: `plan` (raciocínio escrito antes das edições),
   `edits` e `justification`;
7. um exemplo resolvido (few-shot), inventado, fora do projeto de exemplo e dos
   projetos do experimento. O [test_agent_examples.py](tests/test_agent_examples.py)
   confere que o exemplo passa pela mesma validação das respostas dos agentes.

O pedido de cada tentativa traz a ocorrência (id, detalhes do DPy, linha), o
código da função com números de linha, o começo do módulo até a primeira função
ou classe (docstring, comentários e imports), as outras atribuições do módulo
(constantes), o outline, os arquivos que importam o módulo e os testes que vão
rodar. O começo do módulo mostra o texto exato dos imports, que o outline
reescreve numa linha só, para o agente saber onde inserir um import novo. A
partir da 2ª tentativa, o pedido traz também a resposta anterior, o motivo e o
erro. A partir da 3ª, traz ainda uma linha por tentativa anterior a essa, com o
motivo e o começo do erro, para o agente não repetir o que já falhou: na
temperatura 0, o mesmo pedido tende a gerar a mesma resposta.

Os 11 agentes, um por smell, em [agents/](src/py_smell_agents/agents/):

| Agente | Smell | Refatoração |
| --- | --- | --- |
| ComplexConditionalAgent | Complex conditional | Decompose Conditional (partes com nome, até 2 `and`/`or` cada) |
| ComplexMethodAgent | Complex method | Extract Method (decisões para funções novas) |
| EmptyCatchAgent | Empty catch block | registrar a exceção com `logging` ou `contextlib.suppress` |
| LongIdentifierAgent | Long identifier | Rename (em todos os usos, inclusive testes) |
| LongLambdaAgent | Long Lambda Function | função nomeada no lugar do lambda |
| LongMessageChainAgent | Long message chain | Hide Delegate ou Extract Variable |
| LongMethodAgent | Long method | Extract Method (blocos coesos para funções novas) |
| LongParameterAgent | Long parameter list | Introduce Parameter Object ou Preserve Whole Object, atualizando os chamadores |
| LongStatementAgent | Long statement | Extract Variable |
| MagicNumberAgent | Magic number | Replace Magic Number with Symbolic Constant |
| MissingDefaultAgent | Missing default | `case _` com o comportamento atual |

Os agentes que mudam assinaturas ou nomes (LongParameterAgent e
LongIdentifierAgent) podem editar os testes para acompanhar a mudança; o
edit_guard recusa as edições que mudam o que os testes verificam. Para ver o
prompt completo de um agente:

```python
from py_smell_agents.agents.magic_number import MagicNumberAgent
from py_smell_agents.agents.prompts import system_prompt

print(system_prompt(MagicNumberAgent.prompt))
```

## Execução de um arquivo

O grafo principal ([graph.py](src/py_smell_agents/graph.py)) faz uma execução
sobre um arquivo, a partir só do repositório e do caminho do arquivo:

Preparando → SmellDetector → StructuralAnalyzer → RefactorSupervisor ⇄
Ocorrencia → Finalizando

- **Preparando:** cria o worktree e o branch `refactor/<módulo>/run-<n>` e grava
  o `summary_run-<n>.json` como `incomplete`.
- **SmellDetector** e **StructuralAnalyzer:** detectam os smells do arquivo (só
  os tipos escolhidos entram na fila) e levantam a estrutura dele.
- **RefactorSupervisor** ([refactor_supervisor.py](src/py_smell_agents/refactor_supervisor.py)):
  escolhe a próxima ocorrência e o agente do tipo dela. Os smells locais vêm
  primeiro e Long method e Complex method por último, porque a extração de
  método move código para funções novas; em cada grupo, vale a ordem das
  linhas. Depois de cada ocorrência resolvida, reencontra as pendentes no
  arquivo alterado (mesma chave e a linha mais próxima da prevista pelo diff;
  se a função foi renomeada, vale o nome novo); as que sumiram ficam `skipped`,
  com `removed_by`.
- **Ocorrencia:** o ciclo de vida da ocorrência. O agente recebe a posição
  atual dela; o id e a linha registrados continuam os da detecção inicial.
- **Finalizando:** remove o worktree (o branch fica) e fecha o summary como
  `complete`.

Se algo falhar no meio (por exemplo, o provedor fora do ar mesmo depois das
novas tentativas), a execução vai direto para Finalizando: o worktree é
removido, o branch e os resultados parciais ficam, e o summary fica
`incomplete`, com o erro. Uma execução interrompida à força também fica
`incomplete`, porque o summary só muda no fim.

```bash
uv run py-smell-agents caminho/do/repo pacote/modulo.py
uv run py-smell-agents caminho/do/repo pacote/modulo.py --smells "Magic number" \
    --temperature 0.2 --python caminho/do/projeto/.venv/Scripts/python.exe
```

Sem `--smells`, a execução processa os 11 tipos. Com `--occurrences`, processa
só as ocorrências indicadas (os `occurrence_id` do DPy); um id que não existe
interrompe a execução. O `--python` é o interpretador do projeto alvo, usado
para rodar os testes dele (padrão: o deste projeto). No código:

```python
from py_smell_agents.graph import RunConfig, run_file

summary = run_file("caminho/do/repo", "pacote/modulo.py", ["Magic number"], RunConfig())
```

## API

A API ([api/](src/py_smell_agents/api/)) recebe os mesmos parâmetros da linha
de comando e roda a mesma execução, de forma assíncrona:

```bash
uv run py-smell-agents-api               # http://127.0.0.1:8000 (--host, --port)
```

- `GET /folders?path=...` lista as subpastas de um caminho e indica quais são
  repositórios git; sem caminho, a pasta pessoal e os discos.
- `GET /files?repo_path=...` lista os arquivos Python do repositório.
- `GET /python?repo_path=...` procura um ambiente virtual na raiz do repositório
  (`.venv`, `venv` ou `env`) e devolve o Python dele, se executar e tiver o
  pytest; senão, uma mensagem dizendo o que falta.
- `POST /analysis` com `repo_path`, `target_file` e, opcional, `python` devolve,
  antes da refatoração, o código do arquivo, as ocorrências que o DPy detecta e
  o resultado dos testes relacionados.
- `POST /refactor` com `repo_path`, `target_file` e, opcionais, `smell_types`,
  `occurrence_ids` (as ocorrências escolhidas, de uma a todas), `temperature` e
  `python`. Confere na hora se o repositório e o arquivo existem, põe o pedido
  na fila e responde `202` com o `job_id`. Responde `409` se o repositório tem
  arquivos Python modificados, novos ou removidos sem commit: a execução parte
  do último commit, então essas mudanças ficariam de fora, e as ocorrências
  vistas na pasta poderiam não existir no commit. A análise devolve o mesmo
  aviso em `uncommitted`, e a interface desabilita o botão Refatorar.
- `GET /refactor/{job_id}` devolve o `status` (`queued`, `running`, `finished`
  ou `failed`), o andamento (`progress`: branch, total de ocorrências, a atual,
  a tentativa, o passo do ciclo em andamento, quantas tentativas já terminaram e
  os resultados já prontos) e, no fim, o `summary` da execução (o mesmo
  `summary_run-<n>.json`) ou o `error`, se a execução nem chegou a um summary.
- `GET /refactor/{job_id}/attempts` (opcional `occurrence_id`) devolve as
  tentativas já terminadas, também durante a execução: plano, edições,
  justificativa, ferramentas chamadas, motivo, erro e tokens (o mesmo registro do
  `attempts_run-<n>.jsonl`).
- `GET /refactor/{job_id}/results`, depois que o pedido termina, devolve o
  resultado de cada ocorrência e, nas resolvidas, o código antes e depois de
  cada arquivo alterado, tirado do commit da ocorrência no branch.
- `GET /agents` lista o agente especializado de cada tipo de smell.

Os pedidos rodam um por vez, na ordem de chegada: dois pedidos no mesmo
repositório disputariam os branches e os worktrees. A situação dos pedidos fica
só na memória do servidor; os resultados ficam em `runs/`. A documentação
interativa fica em `http://127.0.0.1:8000/docs`.

```bash
curl -X POST http://127.0.0.1:8000/refactor -H "Content-Type: application/json" \
    -d '{"repo_path": "caminho/do/repo", "target_file": "pacote/modulo.py"}'
curl http://127.0.0.1:8000/refactor/<job_id>
```

## Interface

A mesma API serve uma interface web em `http://127.0.0.1:8000`
([api/ui/](src/py_smell_agents/api/ui/)), com o layout do VS Code e o tema
Dracula. É feita com módulos JavaScript nativos do navegador, sem etapa de
build, organizados em pastas por funcionalidade. Ela usa só as rotas acima:

- **Explorer:** o repositório, digitado (Enter abre) ou escolhido pelo botão de pasta, que
  abre um seletor no estilo do VS Code: repositórios recentes, pasta pessoal,
  discos e subpastas, com os repositórios git marcados (rota `GET /folders`,
  que lista só nomes de pastas). Também o ambiente virtual do projeto, que é
  preenchido ao abrir o repositório se ele tiver um `.venv` com o pytest. Um
  caminho digitado fica guardado para aquele repositório. Por fim, a árvore dos
  arquivos Python.
- **Editor** ([Monaco](https://microsoft.github.io/monaco-editor/)): o arquivo,
  com os smells marcados na margem e sublinhados; o detalhe do DPy aparece ao
  passar o mouse. Vermelho indica as ocorrências escolhidas; laranja, as demais.
- **Problemas:** as ocorrências agrupadas por tipo, com caixas para escolher de
  uma a todas; clicar numa ocorrência leva à linha dela.
- **Testes:** o resultado dos testes relacionados, antes da refatoração.
- **Saída e barra de status:** o andamento da execução (ocorrência atual,
  tentativa e o resultado de cada uma).
- **Resultados:** agente, status, tentativas, motivos das falhas, testes,
  tokens, tempo e smells novos de cada ocorrência; nas resolvidas, o diff lado
  a lado do antes e depois.
- **Agentes** (segundo ícone da barra da esquerda): um resumo das ocorrências
  escolhidas (resolvidas, em andamento, não resolvidas, aguardando) e três
  seções: a fila do RefactorSupervisor, na ordem em que ele processa as
  ocorrências (antes de refatorar, a ordem prevista para as marcadas), com o
  agente de cada uma e, na que está rodando, a tentativa e o passo; os agentes
  com ocorrências no arquivo; e os agentes sem ocorrências, numa seção fechada.
  Escolher uma ocorrência abre a linha do tempo dela: o ciclo
  (Baseline → Raciocinando → Aplicando → Validando → resultado), com o passo
  atual aceso durante a execução ou o passo em que a última tentativa parou, e
  um cartão por tentativa com o plano do agente, as ferramentas chamadas, as
  edições, a justificativa, o erro e os tokens.

As abas do editor (arquivo, diff e linha do tempo) fecham pelo × ou com o botão
do meio do mouse; fechar a do arquivo não descarta a análise, e clicar numa
ocorrência ou no arquivo a reabre. O Monaco e os ícones (Codicons) vêm de um
CDN, então a interface precisa de internet. Ela lembra o último repositório e arquivo abertos, e um link como
`http://127.0.0.1:8000/?repo=C:/caminho/do/repo&file=pacote/modulo.py` abre
direto um arquivo.

## Resultados de cada execução

Cada execução grava em `runs/<projeto>/<módulo>/`
([run_output.py](src/py_smell_agents/run_output.py)), com o mesmo número do
branch `refactor/<módulo>/run-<n>`:

```
runs/loja-api/orders.service/
  smells_detected_run-1.json        # ocorrências detectadas no início
  occurrence_outcomes_run-1.jsonl   # uma linha por ocorrência
  attempts_run-1.jsonl              # resposta do agente em cada tentativa
  diffs_run-1/<occurrence_id>.patch # diff de cada ocorrência resolvida
  summary_run-1.json                # complete/incomplete, tipos, modelo, totais
```

O `run_id` dentro dos JSONs é `<projeto>/<módulo>/run-<n>`. Se um branch for
apagado e o número reutilizado, os resultados antigos com esse número são
substituídos. O `attempts_run-<n>.jsonl` guarda, por tentativa, o plano, as
edições, a justificativa, o motivo e o erro da falha, as ferramentas chamadas e
os tokens; serve para entender as falhas e ajustar os prompts. Na análise,
descarte as execuções cujo `summary_run-<n>.json` não esteja `complete`.

## Comandos

```bash
uv run py-smell-agents <repo> <arquivo>  # uma execução sobre o arquivo
uv run py-smell-agents-api               # API em http://127.0.0.1:8000
uv run pytest            # testes
uv run pytest -m llm -s  # testes com o LLM do .env (gastam tokens)
uv run pytest -m llm -s -k "Empty or Missing"  # só os agentes desses smells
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
  refactor_supervisor.py # RefactorSupervisor (ordem, agente de cada tipo, ocorrências pendentes)
  occurrence_lifecycle.py # ciclo de vida da ocorrência (subgrafo LangGraph)
  run_output.py       # resultados de cada execução em runs/
  project_index.py    # grafo de imports e testes relacionados a um arquivo
  agents/             # agentes especializados
    base.py                 # contrato comum dos agentes
    smell_agent.py          # base dos agentes (create_agent + ferramentas)
    prompts.py              # system prompt comum e pedido de cada tentativa
    complex_conditional.py  # ComplexConditionalAgent
    complex_method.py       # ComplexMethodAgent
    empty_catch.py          # EmptyCatchAgent
    long_identifier.py      # LongIdentifierAgent
    long_lambda.py          # LongLambdaAgent
    long_message_chain.py   # LongMessageChainAgent
    long_method.py          # LongMethodAgent
    long_parameter.py       # LongParameterAgent
    long_statement.py       # LongStatementAgent
    magic_number.py         # MagicNumberAgent
    missing_default.py      # MissingDefaultAgent
  analysis/           # nós de análise
    structural_analyzer.py  # StructuralAnalyzer (estrutura do arquivo alvo com ast)
    smell_detector.py       # SmellDetector (implementation smells com o DPy)
  api/                # API FastAPI
    models.py               # formato dos pedidos, do andamento e dos resultados
    jobs.py                 # JobQueue: pedidos em fila, um por vez, e o andamento
    folders.py              # pastas do computador, para escolher o repositório
    environment.py          # ambiente virtual do projeto alvo, para os testes
    analysis.py             # código, smells e testes do arquivo antes da refatoração
    results.py              # antes e depois de cada ocorrência, pelos commits
    routes.py               # rotas da API
    app.py                  # create_app e o comando que sobe o servidor
    ui/                     # interface: módulos JS nativos e CSS, por funcionalidade
      index.html, main.js   # página e inicialização
      core/                 # DOM, chamadas à API, estado, barra de status, cores
      explorer/             # repositório, ambiente virtual, árvore, seletor de pastas
      editor/               # Monaco com o tema Dracula, marcadores dos smells, diff, abas
      panel/                # Problemas, Testes, Saída e Resultados
      run/                  # envio do pedido e acompanhamento da execução
      agents/               # visão dos Agentes e linha do tempo das tentativas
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
