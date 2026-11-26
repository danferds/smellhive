"""The sampled occurrences of each project in the dataset (dataset/dataset.csv), the
projects and the runs already completed in each condition."""

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from smellhive.api.environment import find_python
from smellhive.experiment.tables import read_csv
from smellhive.run_output import RUNS_DIR
from smellhive.workspace_manager import module_name, uncommitted_python

DEFAULT_OUTPUT = RUNS_DIR / "experimento"
DATASET = RUNS_DIR.parent / "dataset" / "dataset.csv"
CANDIDATES = DATASET.with_name("candidates.csv")
DATASET_KEYS = ("project", "commit", "file", "occurrence_id")
REPETITIONS = 3
# The run folders keep the names they have in the experiment's records.
FOLDERS = {"multiagent": "multiagente", "opencode": "opencode"}


@dataclass(frozen=True)
class Target:
    """A file of the experiment and the occurrences chosen in it."""

    project: str
    file: str  # relative to the project root
    occurrence_ids: tuple[str, ...]
    commit: str = ""  # where the runs start from; empty is not checked

    @property
    def module(self) -> str:
        return module_name(self.file)

    def runs_dir(self, output: str | Path, condition: str) -> Path:
        return Path(output) / FOLDERS[condition] / self.project / self.module


@dataclass(frozen=True)
class Project:
    name: str
    repo: Path
    python: str  # interpreter of the project's virtual environment
    environment: str  # where the interpreter came from, for the log


def read_dataset(path: str | Path, project: str) -> list[Target]:
    """The project's files in the dataset sample, in the order in which they appear,
    each one with its sampled occurrences."""
    rows = [r for r in sample_rows(path, DATASET_KEYS) if r["project"] == project]
    commits = {r["commit"] for r in rows}
    if len(commits) > 1:
        raise ValueError(
            f"{path}: {project} appears with more than one commit "
            f"({', '.join(sorted(commits))})."
        )
    grouped: dict[str, list[str]] = {}
    for row in rows:
        ids = grouped.setdefault(row["file"].replace("\\", "/"), [])
        if row["occurrence_id"] and row["occurrence_id"] not in ids:
            ids.append(row["occurrence_id"])
    commit = commits.pop() if commits else ""
    return [Target(project, f, tuple(ids), commit) for f, ids in grouped.items() if ids]


def dataset_projects(path: str | Path) -> list[str]:
    """The projects with occurrences in the sample."""
    return sorted({r["project"] for r in sample_rows(path, ("project",))})


def sample_rows(path: str | Path, columns: tuple[str, ...]) -> list[dict]:
    """The sampled rows of the dataset (sampled = 1)."""
    rows = read_csv(path, (*columns, "sampled"))
    if rows and not any(r["sampled"] for r in rows):
        raise ValueError(
            f"{path}: the sample has not been drawn yet; run the sample subcommand."
        )
    return [r for r in rows if r["sampled"] == "1"]


def open_project(projects_dir: str | Path, name: str, commit: str = "") -> Project:
    repo = (Path(projects_dir) / name).resolve()
    if not (repo / ".git").exists():
        raise ValueError(f"{repo} is not a git repository.")
    if pending := uncommitted_python(repo):
        raise ValueError(
            f"{name} has uncommitted changes in Python files: " + ", ".join(pending[:5])
        )
    if commit and (head := head_commit(repo)) != commit:
        raise ValueError(
            f"{name} is at commit {head[:12]}, but the dataset is from {commit[:12]}; "
            "check it out."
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
    """Summaries of the complete runs over the same occurrences, in the order of the
    run number."""
    found = []
    for path in Path(directory).glob("summary_run-*.json"):
        summary = json.loads(path.read_text(encoding="utf-8"))
        if summary.get("status") == "complete" and set(
            summary.get("occurrence_ids") or ()
        ) == set(occurrence_ids):
            found.append(summary)
    return sorted(found, key=run_number)


def run_number(summary: dict) -> int:
    """The n of run_id = <project>/<module>/run-<n>."""
    return int(summary["run_id"].rsplit("run-", 1)[1])
