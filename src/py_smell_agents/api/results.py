"""Resultados de um pedido, com o antes e o depois de cada ocorrência resolvida.
"""

import subprocess
from pathlib import Path

from py_smell_agents.api.models import FileChange, Job, OccurrenceResult, Results


def results(job: Job) -> Results:
    repo = Path(job.request.repo_path)
    commits = _commits(repo, job.progress.branch) if job.progress.branch else {}
    occurrences = []
    for outcome in job.progress.outcomes:
        sha = commits.get(outcome.occurrence_id)
        changes = []
        if sha and outcome.status == "resolved":
            changes = [
                FileChange(
                    path=file,
                    before=_git(repo, "show", f"{sha}^:{file}"),
                    after=_git(repo, "show", f"{sha}:{file}"),
                )
                for file in outcome.files_changed
            ]
        occurrences.append(OccurrenceResult(outcome=outcome, changes=changes))
    return Results(job_id=job.job_id, summary=job.summary, occurrences=occurrences)


def _commits(repo: Path, branch: str) -> dict[str, str]:
    lines = _git(repo, "log", branch, "--format=%H %s").splitlines()
    return {subject: sha for sha, _, subject in (line.partition(" ") for line in lines)}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    ).stdout
