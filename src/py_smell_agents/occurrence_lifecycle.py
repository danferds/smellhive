"""Ciclo de vida de uma ocorrência como subgrafo LangGraph."""

import sys
import time
from dataclasses import dataclass
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from py_smell_agents.agents.base import (
    AgentRequest,
    PreviousAttempt,
    RefactoringAgent,
)
from py_smell_agents.analysis.structural_analyzer import ProjectStructure
from py_smell_agents.contracts import (
    MAX_ATTEMPTS,
    AttemptRecord,
    Occurrence,
    OccurrenceOutcome,
    Reason,
    RefactoringOutput,
    TokenUsage,
)
from py_smell_agents.run_output import RunOutput
from py_smell_agents.transformation.apply_refactoring import apply_refactoring
from py_smell_agents.transformation.revert_refactoring import revert_refactoring
from py_smell_agents.transformation.targeted_test_runner import TestBaseline
from py_smell_agents.transformation.validation import ValidationResult, validate
from py_smell_agents.workspace_manager import WorkspaceManager

RECURSION_LIMIT = 100


@dataclass
class LifecycleContext:
    workspace: WorkspaceManager
    agent: RefactoringAgent
    output: RunOutput
    structure: ProjectStructure
    model: str
    temperature: float
    python: str = sys.executable
    max_attempts: int = MAX_ATTEMPTS


class OccurrenceState(TypedDict, total=False):
    # entrada
    occurrence: Occurrence  # na posição atual; o id é o da detecção inicial
    smells_before: list[Occurrence]  # detecção atual do arquivo alvo
    line: int | None  # linha da detecção inicial, para o outcome
    # andamento
    started: float
    base_commit: str
    baseline_files: list[str]
    baseline_outcomes: dict[str, str]
    attempt: int
    attempt_reasons: list[Reason | None]
    last_reason: Reason | None  # motivo da falha da tentativa atual
    previous: PreviousAttempt | None
    earlier: list[PreviousAttempt]  # tentativas antes da anterior
    refactoring: RefactoringOutput | None  # None se o agente não respondeu
    tool_calls: list[str]  # da tentativa atual
    attempt_tokens: TokenUsage  # da tentativa atual
    last_attempt: AttemptRecord
    files_changed: list[str]
    validation: ValidationResult | None  # None se a tentativa falhou antes
    tokens: TokenUsage  # soma das tentativas
    # saída
    outcome: OccurrenceOutcome
    smells_after: list[Occurrence]  # detecção do arquivo alvo ao final


Ctx = Runtime[LifecycleContext]


def baseline(state: OccurrenceState, runtime: Ctx) -> dict:
    """Testes antes da 1ª tentativa; vale para todas as tentativas."""
    ctx = runtime.context
    tests = TestBaseline.for_target(ctx.workspace, state["occurrence"].file, ctx.python)
    return {
        "started": time.monotonic(),
        "base_commit": ctx.workspace.head(),
        "baseline_files": sorted(str(f) for f in tests.files),
        "baseline_outcomes": tests.outcomes,
        "attempt": 0,
        "attempt_reasons": [],
        "previous": None,
        "earlier": [],
        "tokens": TokenUsage(),
    }


def raciocinando(state: OccurrenceState, runtime: Ctx) -> dict:
    ctx = runtime.context
    attempt = state["attempt"] + 1
    response = ctx.agent.refactor(
        AgentRequest(
            occurrence=state["occurrence"],
            structure=ctx.structure,
            attempt=attempt,
            previous=state["previous"],
            earlier=state["earlier"],
        )
    )
    update = {
        "attempt": attempt,
        "refactoring": response.output,
        "tool_calls": response.tool_calls,
        "attempt_tokens": response.tokens,
        "tokens": state["tokens"] + response.tokens,
        "last_reason": None,
        "files_changed": [],
        "validation": None,
    }
    if response.output is None:
        error = response.error or "The agent returned no refactoring."
        update |= _end_attempt(state | update, ctx, "no_output", error)
    return update


def aplicando(state: OccurrenceState, runtime: Ctx) -> dict:
    ctx = runtime.context
    result = apply_refactoring(
        ctx.workspace.path, state["refactoring"], state["occurrence"]
    )
    if not result.applied:
        return _end_attempt(state, ctx, result.reason, result.error)
    return {"files_changed": result.files_changed}


def validando(state: OccurrenceState, runtime: Ctx) -> dict:
    ctx = runtime.context
    tests = TestBaseline(
        ctx.workspace, ctx.python, state["baseline_files"], state["baseline_outcomes"]
    )
    result = validate(
        ctx.workspace,
        state["occurrence"],
        state["smells_before"],
        state["files_changed"],
        tests,
    )
    update = {
        "validation": result,
        "baseline_files": sorted(str(f) for f in tests.files),
        "baseline_outcomes": tests.outcomes,
    }
    if result.success:
        return update | _end_attempt(state, ctx)
    return update | _end_attempt(state, ctx, result.reason, result.error)


def restaurando(state: OccurrenceState, runtime: Ctx) -> dict:
    revert_refactoring(runtime.context.workspace)
    return {}


def revertendo(state: OccurrenceState, runtime: Ctx) -> dict:
    revert_refactoring(runtime.context.workspace)
    return {"smells_after": state["smells_before"]}


def resolvida(state: OccurrenceState, runtime: Ctx) -> dict:
    """Sucesso: commit no branch da execução, diff e registro do outcome."""
    ctx = runtime.context
    occurrence, refactoring = state["occurrence"], state["refactoring"]
    message = f"{occurrence.occurrence_id}\n\n{refactoring.justification}"
    head = ctx.workspace.commit(message, state["files_changed"])
    patch = ctx.workspace.diff(state["base_commit"], head)
    ctx.output.write_patch(occurrence.occurrence_id, patch)
    return {
        "outcome": _record(state, ctx, resolved=True),
        "smells_after": state["validation"].smells_after,
    }


def nao_resolvida(state: OccurrenceState, runtime: Ctx) -> dict:
    return {"outcome": _record(state, runtime.context, resolved=False)}


def _end_attempt(
    state: OccurrenceState,
    ctx: LifecycleContext,
    reason: Reason | None = None,
    error: str | None = None,
) -> dict:
    """Fecha a tentativa: grava a resposta do agente no attempts_run-<n>.jsonl
    e, se ela falhou, guarda o motivo e o erro para a próxima tentativa; a
    tentativa anterior a ela passa para o histórico."""
    record = AttemptRecord(
        run_id=ctx.output.run_id,
        occurrence_id=state["occurrence"].occurrence_id,
        attempt=state["attempt"],
        reason=reason,
        error=error,
        output=state["refactoring"],
        tool_calls=state["tool_calls"],
        tokens=state["attempt_tokens"],
    )
    ctx.output.append_attempt(record)
    reasons = [*state["attempt_reasons"], reason]
    if reason is None:
        return {"attempt_reasons": reasons, "last_attempt": record}
    earlier = state["earlier"]
    if state["previous"]:
        earlier = [*earlier, state["previous"]]
    return {
        "last_attempt": record,
        "last_reason": reason,
        "attempt_reasons": reasons,
        "earlier": earlier,
        "previous": PreviousAttempt(
            output=state["refactoring"], reason=reason, error=error
        ),
    }


def _after_attempt_step(state: OccurrenceState, runtime: Ctx, success_node: str):
    if state.get("last_reason") is None:
        return success_node
    if state["attempt"] < runtime.context.max_attempts:
        return "Restaurando"
    return "Revertendo"


def _after_reasoning(state: OccurrenceState, runtime: Ctx) -> str:
    return _after_attempt_step(state, runtime, "Aplicando")


def _after_apply(state: OccurrenceState, runtime: Ctx) -> str:
    return _after_attempt_step(state, runtime, "Validando")


def _after_validation(state: OccurrenceState, runtime: Ctx) -> str:
    return _after_attempt_step(state, runtime, "Resolvida")


def _record(
    state: OccurrenceState, ctx: LifecycleContext, resolved: bool
) -> OccurrenceOutcome:
    """Monta a linha do occurrence_outcomes e a grava. Os critérios e os testes
    são os da última tentativa (ausentes se ela falhou antes de validar)."""
    occurrence = state["occurrence"]
    validation = state.get("validation")
    outcome = OccurrenceOutcome(
        run_id=ctx.output.run_id,
        target_file=occurrence.file,
        occurrence_id=occurrence.occurrence_id,
        smell_type=occurrence.smell_type,
        function_name=occurrence.function_name,
        line=state["line"],
        status="resolved" if resolved else "unresolved",
        attempts=state["attempt"],
        attempt_reasons=state["attempt_reasons"],
        reason=None if resolved else state["last_reason"],
        last_error=None if resolved else state["previous"].error,
        syntax_ok=validation.syntax_ok if validation else None,
        smell_removed=validation.smell_removed if validation else None,
        tests_ok=validation.tests_ok if validation else None,
        smells_introduced=validation.smells_introduced if resolved else {},
        files_changed=state["files_changed"] if resolved else [],
        tests=validation.tests if validation else None,
        tokens=state["tokens"],
        duration_s=round(time.monotonic() - state["started"], 2),
        model=ctx.model,
        temperature=ctx.temperature,
    )
    ctx.output.append_outcome(outcome)
    return outcome


def build_lifecycle_graph():
    graph = StateGraph(OccurrenceState, context_schema=LifecycleContext)
    graph.add_node("Baseline", baseline)
    graph.add_node("Raciocinando", raciocinando)
    graph.add_node("Aplicando", aplicando)
    graph.add_node("Validando", validando)
    graph.add_node("Restaurando", restaurando)
    graph.add_node("Revertendo", revertendo)
    graph.add_node("Resolvida", resolvida)
    graph.add_node("NaoResolvida", nao_resolvida)

    graph.add_edge(START, "Baseline")
    graph.add_edge("Baseline", "Raciocinando")
    graph.add_conditional_edges(
        "Raciocinando", _after_reasoning, ["Aplicando", "Restaurando", "Revertendo"]
    )
    graph.add_conditional_edges(
        "Aplicando", _after_apply, ["Validando", "Restaurando", "Revertendo"]
    )
    graph.add_conditional_edges(
        "Validando", _after_validation, ["Resolvida", "Restaurando", "Revertendo"]
    )
    graph.add_edge("Restaurando", "Raciocinando")
    graph.add_edge("Revertendo", "NaoResolvida")
    graph.add_edge("Resolvida", END)
    graph.add_edge("NaoResolvida", END)
    return graph.compile()


lifecycle_graph = build_lifecycle_graph()


def run_occurrence(
    occurrence: Occurrence,
    smells_before: list[Occurrence],
    context: LifecycleContext,
    line: int | None = None,
) -> OccurrenceState:
    """Processa uma ocorrência do início ao fim e devolve o estado final. Se as
    linhas se deslocaram, line é a da detecção inicial (vai para o outcome)."""
    return lifecycle_graph.invoke(
        {
            "occurrence": occurrence,
            "smells_before": smells_before,
            "line": occurrence.line_start if line is None else line,
        },
        context=context,
        config={"recursion_limit": RECURSION_LIMIT},
    )
