"""Resultados de cada execução, em runs/<projeto>/<módulo>/.

Os nomes levam o número da execução, o mesmo do branch refactor/<módulo>/run-<n>:
    smells_detected_run-<n>.json
    occurrence_outcomes_run-<n>.jsonl
    attempts_run-<n>.jsonl
    diffs_run-<n>/<occurrence_id>.patch
    summary_run-<n>.json
"""

import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from py_smell_agents.contracts import AttemptRecord, OccurrenceOutcome, RunSummary
from py_smell_agents.workspace_manager import WorkspaceManager

RUNS_DIR = Path(__file__).resolve().parents[2] / "runs"
UNSAFE_CHARS = re.compile(r'[<>:"/\\|?*]')  # proibidos em nomes de arquivo no Windows


@dataclass(frozen=True)
class RunOutput:
    run_id: str  # <projeto>/<módulo>/run-<n>
    directory: Path  # runs/<projeto>/<módulo>
    run: int

    @classmethod
    def for_workspace(
        cls, workspace: WorkspaceManager, runs_dir: str | Path = RUNS_DIR
    ) -> "RunOutput":
        project = workspace.repo.name
        return cls(
            run_id=f"{project}/{workspace.module}/run-{workspace.run}",
            directory=Path(runs_dir) / project / workspace.module,
            run=workspace.run,
        )

    @property
    def smells_path(self) -> Path:
        return self.directory / f"smells_detected_run-{self.run}.json"

    @property
    def outcomes_path(self) -> Path:
        return self.directory / f"occurrence_outcomes_run-{self.run}.jsonl"

    @property
    def attempts_path(self) -> Path:
        return self.directory / f"attempts_run-{self.run}.jsonl"

    @property
    def diffs_dir(self) -> Path:
        return self.directory / f"diffs_run-{self.run}"

    @property
    def summary_path(self) -> Path:
        return self.directory / f"summary_run-{self.run}.json"

    def reset(self) -> None:
        self.smells_path.unlink(missing_ok=True)
        self.outcomes_path.unlink(missing_ok=True)
        self.attempts_path.unlink(missing_ok=True)
        self.summary_path.unlink(missing_ok=True)
        shutil.rmtree(self.diffs_dir, ignore_errors=True)

    def write_summary(self, summary: RunSummary) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        self.summary_path.write_text(
            summary.model_dump_json(indent=2), encoding="utf-8", newline="\n"
        )

    def append_outcome(self, outcome: OccurrenceOutcome) -> None:
        self._append(self.outcomes_path, outcome.to_json_line())

    def append_attempt(self, attempt: AttemptRecord) -> None:
        self._append(self.attempts_path, attempt.to_json_line())

    def _append(self, path: Path, line: str) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")

    def write_patch(self, occurrence_id: str, patch: str) -> Path:
        self.diffs_dir.mkdir(parents=True, exist_ok=True)
        path = self.diffs_dir / f"{patch_name(occurrence_id)}.patch"
        path.write_text(patch, encoding="utf-8", newline="\n")
        return path


def patch_name(occurrence_id: str) -> str:
    return UNSAFE_CHARS.sub("_", occurrence_id)
