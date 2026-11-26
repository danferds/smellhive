"""run subcommand: runs the multi-agent system and OpenCode on the projects of the
sample, one project at a time.
"""

import json
import math
import subprocess
import sys
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path

from smellhive.experiment.model_info import API
from smellhive.experiment.selection import Target, completed_runs

CONDITIONS = ("multiagent", "opencode")
RETRIES = 2
RETRY_WAIT_S = 600
MIN_CREDIT = 2.0


def project_order(projects: list[str], candidates: list[dict]) -> list[str]:
    """The projects in the order in which the candidates were drawn."""
    order = {r["project"]: int(r["order"]) for r in candidates if r["order"]}
    return sorted(projects, key=lambda p: (order.get(p, math.inf), p))


def complete_files(
    targets: list[Target], output: str | Path, condition: str, repetitions: int
) -> int:
    """How many files already have their complete runs in the condition."""
    return sum(
        len(completed_runs(t.runs_dir(output, condition), t.occurrence_ids))
        >= repetitions
        for t in targets
    )


def progress_table(
    targets: dict[str, list[Target]], output: str | Path, repetitions: int
) -> list[str]:
    """Files with their complete runs out of the total, by project and condition."""
    totals = dict.fromkeys(CONDITIONS, 0)
    rows = [("project", *CONDITIONS)]
    for project, files in targets.items():
        cells = []
        for condition in CONDITIONS:
            done = complete_files(files, output, condition, repetitions)
            totals[condition] += done
            cells.append(f"{done}/{len(files)}")
        rows.append((project, *cells))
    size = sum(len(files) for files in targets.values())
    rows.append(("total", *(f"{totals[c]}/{size}" for c in CONDITIONS)))
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    return [
        "  ".join(cell.ljust(w) for cell, w in zip(row, widths, strict=True)).rstrip()
        for row in rows
    ]


def key_status(key: str) -> dict:
    """Spending and limit of the key on OpenRouter. The account balance is only
    available with a management key; with a regular key, the key's limit plays that
    role."""
    request = urllib.request.Request(
        f"{API}/key", headers={"Authorization": f"Bearer {key}"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)["data"]


def describe_credit(status: dict) -> str:
    text = f"Credit: US$ {status.get('usage') or 0:.2f} spent by the key"
    remaining = status.get("limit_remaining")
    if remaining is None:
        return text + "; the key has no limit, so the balance is not checked."
    return text + f", US$ {remaining:.2f} left."


def subcommand(args: list[str]) -> int:
    """Run an experiment subcommand in its own process."""
    cmd = [sys.executable, "-m", "smellhive.experiment.cli", *args]
    return subprocess.run(cmd).returncode


def run_all(
    targets: dict[str, list[Target]],
    projects_dir: str | Path,
    output: str | Path,
    repetitions: int,
    credit: Callable[[], dict],
    command: Callable[[list[str]], int] = subcommand,
    log: Callable[[str], None] = print,
    wait: Callable[[float], None] = time.sleep,
) -> bool:
    """Run the conditions project by project, in the order of targets."""
    for project, files in targets.items():
        for condition in CONDITIONS:
            done = complete_files(files, output, condition, repetitions)
            if done == len(files):
                continue
            for attempt in range(RETRIES + 1):
                if attempt:
                    log(
                        f"{project} {condition}: new attempt "
                        f"({attempt} of {RETRIES}) in {RETRY_WAIT_S // 60} min"
                    )
                    wait(RETRY_WAIT_S)
                if not _enough_credit(credit, log):
                    log(f"Stopped before {project} {condition}.")
                    _log_table(targets, output, repetitions, log)
                    return False
                log(f"{project} {condition}: start ({done}/{len(files)} files)")
                started = time.monotonic()
                code = command(
                    [
                        condition,
                        "--project",
                        project,
                        "--projects-dir",
                        str(projects_dir),
                        "--output",
                        str(output),
                        "--repetitions",
                        str(repetitions),
                    ]
                )
                done = complete_files(files, output, condition, repetitions)
                minutes = (time.monotonic() - started) / 60
                log(
                    f"{project} {condition}: end in {minutes:.0f} min, code "
                    f"{code}, {done}/{len(files)} files complete"
                )
                if done == len(files):
                    break
            else:
                log(f"{project} {condition}: still incomplete; moving on to the next")
    _log_table(targets, output, repetitions, log)
    return all(
        complete_files(files, output, c, repetitions) == len(files)
        for files in targets.values()
        for c in CONDITIONS
    )


def _enough_credit(credit: Callable[[], dict], log: Callable[[str], None]) -> bool:
    try:
        status = credit()
    except Exception as e:
        log(f"Credit not checked ({type(e).__name__}: {e}); going on.")
        return True
    log(describe_credit(status))
    remaining = status.get("limit_remaining")
    if remaining is not None and remaining < MIN_CREDIT:
        log(f"The remaining credit is below US$ {MIN_CREDIT:.2f}.")
        return False
    return True


def _log_table(
    targets: dict[str, list[Target]],
    output: str | Path,
    repetitions: int,
    log: Callable[[str], None],
) -> None:
    log(f"Files with the {repetitions} complete runs:")
    for line in progress_table(targets, output, repetitions):
        log(line)
