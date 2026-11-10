"""As ocorrências sorteadas de cada projeto no dataset (dataset/dataset.csv), os
projetos e as execuções já concluídas de cada condição."""

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from py_smell_agents.api.environment import find_python
from py_smell_agents.experiment.tables import read_csv
from py_smell_agents.run_output import RUNS_DIR
from py_smell_agents.workspace_manager import module_name, uncommitted_python

DEFAULT_OUTPUT = RUNS_DIR / "experimento"
DATASET = RUNS_DIR.parent / "dataset" / "dataset.csv"
CANDIDATES = DATASET.with_name("candidatos.csv")
DATASET_KEYS = ("projeto", "commit", "arquivo", "occurrence_id")
REPETITIONS = 3


@dataclass(frozen=True)
class Target:
    """Um arquivo do experimento e as ocorrências escolhidas nele."""

    project: str
    file: str  # relativo à raiz do projeto
    occurrence_ids: tuple[str, ...]
    commit: str = ""  # de onde as execuções partem; vazio não confere

    @property
    def module(self) -> str:
        return module_name(self.file)

    def runs_dir(self, output: str | Path, condition: str) -> Path:
        return Path(output) / condition / self.project / self.module


@dataclass(frozen=True)
class Project:
    name: str
    repo: Path
    python: str  # interpretador do ambiente virtual do projeto
    environment: str  # de onde veio o interpretador, para o log


def read_dataset(path: str | Path, project: str) -> list[Target]:
    """Os arquivos do projeto na amostra do dataset, na ordem em que aparecem,
    cada um com as suas ocorrências sorteadas."""
    rows = [r for r in sample_rows(path, DATASET_KEYS) if r["projeto"] == project]
    commits = {r["commit"] for r in rows}
    if len(commits) > 1:
        raise ValueError(
            f"{path}: {project} aparece com mais de um commit "
            f"({', '.join(sorted(commits))})."
        )
    grouped: dict[str, list[str]] = {}
    for row in rows:
        ids = grouped.setdefault(row["arquivo"].replace("\\", "/"), [])
        if row["occurrence_id"] and row["occurrence_id"] not in ids:
            ids.append(row["occurrence_id"])
    commit = commits.pop() if commits else ""
    return [Target(project, f, tuple(ids), commit) for f, ids in grouped.items() if ids]


def dataset_projects(path: str | Path) -> list[str]:
    """Os projetos com ocorrências na amostra."""
    return sorted({r["projeto"] for r in sample_rows(path, ("projeto",))})


def sample_rows(path: str | Path, columns: tuple[str, ...]) -> list[dict]:
    """As linhas sorteadas do dataset (amostra = 1)."""
    rows = read_csv(path, (*columns, "amostra"))
    if rows and not any(r["amostra"] for r in rows):
        raise ValueError(
            f"{path}: a amostra ainda não foi sorteada; rode o subcomando sortear."
        )
    return [r for r in rows if r["amostra"] == "1"]


def open_project(projects_dir: str | Path, name: str, commit: str = "") -> Project:
    repo = (Path(projects_dir) / name).resolve()
    if not (repo / ".git").exists():
        raise ValueError(f"{repo} não é um repositório git.")
    if pending := uncommitted_python(repo):
        raise ValueError(
            f"{name} tem mudanças sem commit em arquivos Python: "
            + ", ".join(pending[:5])
        )
    if commit and (head := head_commit(repo)) != commit:
        raise ValueError(
            f"{name} está no commit {head[:12]}, mas o dataset é do {commit[:12]}; "
            "faça o checkout dele."
        )
    env = find_python(repo)
    return Project(name, repo, env.python or sys.executable, env.message)


def head_commit(repo: str | Path) -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def completed_runs(directory: str | Path, occurrence_ids) -> list[dict]:
    """Summaries das execuções completas sobre as mesmas ocorrências, na ordem
    do número da execução."""
    found = []
    for path in Path(directory).glob("summary_run-*.json"):
        summary = json.loads(path.read_text(encoding="utf-8"))
        if summary.get("status") == "complete" and set(
            summary.get("occurrence_ids") or ()
        ) == set(occurrence_ids):
            found.append(summary)
    return sorted(found, key=run_number)


def run_number(summary: dict) -> int:
    """O n de run_id = <projeto>/<módulo>/run-<n>."""
    return int(summary["run_id"].rsplit("run-", 1)[1])
