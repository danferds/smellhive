"""Subcomando multiagente: roda o sistema nas ocorrências escolhidas de cada
arquivo até ter o número de execuções completas pedido."""

from collections.abc import Callable
from pathlib import Path

from py_smell_agents.experiment.selection import (
    REPETITIONS,
    Target,
    completed_runs,
    open_project,
)
from py_smell_agents.graph import RunConfig, run_file

CONDITION = "multiagente"


def run_multiagent(
    targets: list[Target],
    projects_dir: str | Path,
    output: str | Path,
    repetitions: int = REPETITIONS,
    temperature: float = 0.0,
    run: Callable = run_file,
    log: Callable[[str], None] = print,
) -> int:
    runs_dir = Path(output) / CONDITION
    failures = 0
    for target in targets:
        try:
            project = open_project(projects_dir, target.project, target.commit)
        except ValueError as e:
            log(f"{target.project}/{target.file}: {e}")
            failures += 1
            continue
        directory = target.runs_dir(output, CONDITION)
        done = len(completed_runs(directory, target.occurrence_ids))
        if done >= repetitions:
            continue
        log(f"{target.project}/{target.file}: {project.environment}")
        config = RunConfig(
            temperature=temperature, python=project.python, runs_dir=str(runs_dir)
        )
        for _ in range(done, repetitions):
            try:
                summary = run(
                    project.repo,
                    target.file,
                    None,
                    config,
                    occurrence_ids=list(target.occurrence_ids),
                )
            except Exception as e:
                log(f"{target.project}/{target.file}: {type(e).__name__}: {e}")
                failures += 1
                break
            log(_describe(summary))
            if summary.status != "complete":
                failures += 1
                break
    return failures


def _describe(summary) -> str:
    counts = ", ".join(f"{n} {status}" for status, n in summary.outcomes.items())
    text = f"{summary.run_id}: {summary.status}"
    if counts:
        text += f" ({counts})"
    if summary.error:
        text += f" - {summary.error.strip().splitlines()[-1]}"
    return text
