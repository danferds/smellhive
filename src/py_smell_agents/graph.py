"""Grafo principal: uma execução sobre um arquivo do projeto."""

import functools
import os
import sys
import time
import traceback
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import NotRequired, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from py_smell_agents import refactor_supervisor as supervisor
from py_smell_agents.analysis.smell_detector import run_smell_detector
from py_smell_agents.analysis.structural_analyzer import (
    ProjectStructure,
    analyze_structure,
    outline_module,
)
from py_smell_agents.config import max_output_tokens
from py_smell_agents.contracts import (
    MAX_ATTEMPTS,
    Occurrence,
    OccurrenceOutcome,
    RunSummary,
    SmellType,
    TokenUsage,
    utc_now,
)
from py_smell_agents.occurrence_lifecycle import LifecycleContext, run_occurrence
from py_smell_agents.project_index import find_related_tests
from py_smell_agents.refactor_supervisor import TrackedOccurrence
from py_smell_agents.run_output import RUNS_DIR, RunOutput
from py_smell_agents.transformation.targeted_test_runner import (
    baseline_problem,
    run_tests,
    uncollected,
)
from py_smell_agents.workspace_manager import WorkspaceManager


@dataclass
class RunConfig:
    temperature: float = 0.0
    python: str = sys.executable  # interpretador do projeto alvo, para os testes
    max_attempts: int = MAX_ATTEMPTS
    runs_dir: str = str(RUNS_DIR)


class RunInput(TypedDict):
    repo_path: str
    target_file: str  # relativo à raiz do repositório
    smell_types: NotRequired[list[SmellType] | None]
    occurrence_ids: NotRequired[list[str] | None]


class RunResult(TypedDict):
    summary: RunSummary


class RunState(RunInput, total=False):
    repo: str
    worktree: str
    module: str
    run: int
    started: float
    summary: RunSummary
    structure: ProjectStructure
    current: list[Occurrence]  # detecção mais recente do arquivo alvo
    text: str  # texto do arquivo alvo quando as pendentes foram localizadas
    pending: list[TrackedOccurrence]  # na ordem de processamento
    occurrence: TrackedOccurrence | None
    last: str | None  # occurrence_id da última processada
    outcomes: list[OccurrenceOutcome]
    error: str | None


Ctx = Runtime[RunConfig]


def preparando(state: RunState, runtime: Ctx) -> dict:
    """Valida a entrada, cria o worktree e o branch da execução e grava o
    summary inicial (incomplete)."""
    config = _config(runtime)
    smell_types = state.get("smell_types") or list(supervisor.AGENTS)
    missing = [t for t in smell_types if t not in supervisor.AGENTS]
    if missing:
        raise ValueError(f"Sem agente para: {', '.join(missing)}")
    repo = Path(state["repo_path"]).resolve()
    target = (repo / state["target_file"]).resolve()
    if not target.is_file():
        raise FileNotFoundError(target)
    target_file = target.relative_to(repo).as_posix()

    workspace = WorkspaceManager.create(repo, target_file)
    try:
        output = RunOutput.for_workspace(workspace, config.runs_dir)
        output.reset()
        summary = RunSummary(
            run_id=output.run_id,
            target_file=target_file,
            branch=workspace.branch,
            base_commit=workspace.head(),
            smell_types=smell_types,
            occurrence_ids=state.get("occurrence_ids"),
            model=os.getenv("LLM_MODEL") or "unknown",
            provider=os.getenv("LLM_PROVIDER") or None,
            reasoning_effort=os.getenv("LLM_REASONING_EFFORT") or None,
            max_tokens=max_output_tokens(),
            temperature=config.temperature,
        )
        output.write_summary(summary)
    except Exception:
        workspace.remove()
        raise
    return {
        "target_file": target_file,
        "smell_types": smell_types,
        "repo": str(workspace.repo),
        "worktree": str(workspace.path),
        "module": workspace.module,
        "run": workspace.run,
        "started": time.monotonic(),
        "summary": summary,
        "outcomes": [],
        "error": None,
    }


def _guarded(node):
    """Um erro no nó vira o erro da execução, que segue para Finalizando."""

    @functools.wraps(node)
    def run(state: RunState, runtime: Ctx) -> dict:
        try:
            return node(state, runtime)
        except Exception as e:
            traceback.print_exc()
            return {"error": f"{type(e).__name__}: {e}"}

    return run


@_guarded
def verificando_testes(state: RunState, runtime: Ctx) -> dict:
    """Ao menos um teste relacionado precisa passar antes da refatoração: sem
    isso, nenhum teste quebraria e uma refatoração errada passaria na validação."""
    tests = find_related_tests(state["worktree"], [state["target_file"]])
    run = run_tests(state["worktree"], tests, _config(runtime).python)
    if problem := baseline_problem(state["target_file"], run):
        return {"error": problem}
    update = {"uncollected_tests": uncollected(run)}
    return {"summary": state["summary"].model_copy(update=update)}


@_guarded
def smell_detector(state: RunState, runtime: Ctx) -> dict:
    """Detecta os smells do arquivo alvo, grava o smells_detected_run-<n>.json
    e enfileira as ocorrências escolhidas (por tipo e, se houver, por id), na
    ordem de processamento."""
    output = _output(state, runtime)
    report = run_smell_detector(
        state["worktree"], state["target_file"], output.smells_path, output.run_id
    )
    selected = [o for o in report.occurrences if o.smell_type in state["smell_types"]]
    if ids := state.get("occurrence_ids"):
        missing = set(ids) - {o.occurrence_id for o in selected}
        if missing:
            raise ValueError(
                f"Ocorrências não encontradas: {', '.join(sorted(missing))}"
            )
        selected = [o for o in selected if o.occurrence_id in ids]
    return {
        "current": report.occurrences,
        "text": _target_text(state),
        "pending": [
            TrackedOccurrence(original=o, current=o)
            for o in supervisor.processing_order(selected)
        ],
    }


@_guarded
def structural_analyzer(state: RunState, runtime: Ctx) -> dict:
    return {"structure": analyze_structure(state["worktree"], state["target_file"])}


@_guarded
def refactor_supervisor(state: RunState, runtime: Ctx) -> dict:
    """Se a última ocorrência mudou o arquivo, reencontra as pendentes; as que
    sumiram ficam Ignoradas (skipped). Depois escolhe a próxima."""
    pending, outcomes = state["pending"], state["outcomes"]
    update = {}
    text = _target_text(state)
    if text != state["text"]:
        new_line = supervisor.line_mapper(state["text"], text)
        renames = supervisor.renamed_functions(state["text"], text, new_line)
        pending, removed = supervisor.follow(
            pending, state["current"], new_line, renames
        )
        output = _output(state, runtime)
        for tracked in removed:
            outcome = _skipped(tracked, state)
            output.append_outcome(outcome)
            outcomes = [*outcomes, outcome]
        update = {"text": text, "outcomes": outcomes}
    if not pending:
        return update | {"pending": [], "occurrence": None}
    return update | {"pending": pending[1:], "occurrence": pending[0]}


@_guarded
def ocorrencia(state: RunState, runtime: Ctx) -> dict:
    """Ciclo de vida da ocorrência escolhida, com o agente do tipo dela."""
    config = _config(runtime)
    tracked = state["occurrence"]
    occurrence = tracked.current.model_copy(
        update={"occurrence_id": tracked.original.occurrence_id}
    )
    workspace = _workspace(state)
    structure = state["structure"].model_copy(
        update={"outline": outline_module(workspace.path, state["target_file"])}
    )
    context = LifecycleContext(
        workspace=workspace,
        agent=supervisor.make_agent(
            occurrence.smell_type, workspace.path, config.temperature
        ),
        output=_output(state, runtime),
        structure=structure,
        model=state["summary"].model,
        temperature=config.temperature,
        python=config.python,
        max_attempts=config.max_attempts,
    )
    result = run_occurrence(
        occurrence, state["current"], context, line=tracked.original.line_start
    )
    return {
        "current": result["smells_after"],
        "outcomes": [*state["outcomes"], result["outcome"]],
        "last": occurrence.occurrence_id,
        "occurrence": None,
    }


def finalizando(state: RunState, runtime: Ctx) -> dict:
    """Remove o worktree (o branch fica) e fecha o summary."""
    _workspace(state).remove()
    outcomes = state.get("outcomes", [])
    error = state.get("error")
    summary = state["summary"].model_copy(
        update={
            "status": "incomplete" if error else "complete",
            "error": error,
            "outcomes": dict(Counter(o.status for o in outcomes)),
            "tokens": sum((o.tokens for o in outcomes), TokenUsage()),
            "finished_at": utc_now(),
            "duration_s": round(time.monotonic() - state["started"], 2),
        }
    )
    _output(state, runtime).write_summary(summary)
    return {"summary": summary}


def _to(node: str):
    def route(state: RunState) -> str:
        return "Finalizando" if state.get("error") else node

    return route


def _after_supervisor(state: RunState) -> str:
    if state.get("error") or not state.get("occurrence"):
        return "Finalizando"
    return "Ocorrencia"


def build_graph():
    graph = StateGraph(
        RunState,
        context_schema=RunConfig,
        input_schema=RunInput,
        output_schema=RunResult,
    )
    graph.add_node("Preparando", preparando)
    graph.add_node("VerificandoTestes", verificando_testes)
    graph.add_node("SmellDetector", smell_detector)
    graph.add_node("StructuralAnalyzer", structural_analyzer)
    graph.add_node("RefactorSupervisor", refactor_supervisor)
    graph.add_node("Ocorrencia", ocorrencia)
    graph.add_node("Finalizando", finalizando)

    graph.add_edge(START, "Preparando")
    graph.add_edge("Preparando", "VerificandoTestes")
    graph.add_conditional_edges(
        "VerificandoTestes", _to("SmellDetector"), ["SmellDetector", "Finalizando"]
    )
    graph.add_conditional_edges(
        "SmellDetector",
        _to("StructuralAnalyzer"),
        ["StructuralAnalyzer", "Finalizando"],
    )
    graph.add_conditional_edges(
        "StructuralAnalyzer",
        _to("RefactorSupervisor"),
        ["RefactorSupervisor", "Finalizando"],
    )
    graph.add_conditional_edges(
        "RefactorSupervisor", _after_supervisor, ["Ocorrencia", "Finalizando"]
    )
    graph.add_conditional_edges(
        "Ocorrencia", _to("RefactorSupervisor"), ["RefactorSupervisor", "Finalizando"]
    )
    graph.add_edge("Finalizando", END)
    return graph.compile()


graph = build_graph()


def run_file(
    repo_path: str | Path,
    target_file: str | Path,
    smell_types: list[SmellType] | None = None,
    config: RunConfig | None = None,
    occurrence_ids: list[str] | None = None,
    on_update: Callable[[str, dict | None], None] | None = None,
) -> RunSummary:
    """Uma execução completa sobre um arquivo; devolve o summary. Com on_update,
    cada nó, inclusive os do ciclo da ocorrência, é informado ao começar (com
    None) e ao terminar (com o que mudou no estado)."""
    run_input = {
        "repo_path": str(repo_path),
        "target_file": Path(target_file).as_posix(),
        "smell_types": smell_types,
        "occurrence_ids": occurrence_ids,
    }
    context = config or RunConfig()
    if on_update is None:
        return graph.invoke(run_input, context=context)["summary"]
    summary = None
    for _, mode, data in graph.stream(
        run_input,
        context=context,
        stream_mode=["updates", "tasks"],
        subgraphs=True,
    ):
        if mode == "tasks":
            if "input" in data:
                on_update(data["name"], None)
            continue
        for node, update in data.items():
            on_update(node, update or {})
            summary = (update or {}).get("summary", summary)
    return summary


def _config(runtime: Ctx) -> RunConfig:
    return runtime.context or RunConfig()  # invocado sem contexto: padrões


def _workspace(state: RunState) -> WorkspaceManager:
    return WorkspaceManager(
        Path(state["repo"]), Path(state["worktree"]), state["module"], state["run"]
    )


def _output(state: RunState, runtime: Ctx) -> RunOutput:
    return RunOutput.for_workspace(_workspace(state), _config(runtime).runs_dir)


def _target_text(state: RunState) -> str:
    return (Path(state["worktree"]) / state["target_file"]).read_text(encoding="utf-8")


def _skipped(tracked: TrackedOccurrence, state: RunState) -> OccurrenceOutcome:
    """Outcome de uma ocorrência que sumiu com a refatoração da anterior."""
    o, summary = tracked.original, state["summary"]
    return OccurrenceOutcome(
        run_id=summary.run_id,
        target_file=o.file,
        occurrence_id=o.occurrence_id,
        smell_type=o.smell_type,
        function_name=o.function_name,
        line=o.line_start,
        status="skipped",
        attempts=0,
        reason="removed_by_other_occurrence",
        removed_by=state["last"],
        model=summary.model,
        temperature=summary.temperature,
    )
