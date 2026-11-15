"""Subcomando executar: roda o multiagente e o OpenCode nos projetos da amostra,
um projeto de cada vez.
"""

import json
import math
import subprocess
import sys
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path

from py_smell_agents.experiment.model_info import API
from py_smell_agents.experiment.selection import Target, completed_runs

CONDITIONS = ("multiagente", "opencode")
RETRIES = 2
RETRY_WAIT_S = 600
MIN_CREDIT = 2.0


def project_order(projects: list[str], candidates: list[dict]) -> list[str]:
    """Os projetos na ordem em que os candidatos foram sorteados."""
    order = {r["projeto"]: int(r["ordem"]) for r in candidates if r["ordem"]}
    return sorted(projects, key=lambda p: (order.get(p, math.inf), p))


def complete_files(
    targets: list[Target], output: str | Path, condition: str, repetitions: int
) -> int:
    """Quantos arquivos já têm as execuções completas na condição."""
    return sum(
        len(completed_runs(t.runs_dir(output, condition), t.occurrence_ids))
        >= repetitions
        for t in targets
    )


def progress_table(
    targets: dict[str, list[Target]], output: str | Path, repetitions: int
) -> list[str]:
    """Arquivos com as execuções completas sobre o total, por projeto e condição."""
    totals = dict.fromkeys(CONDITIONS, 0)
    rows = [("projeto", *CONDITIONS)]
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
    """Gasto e limite da chave no OpenRouter. O saldo da conta só sai com uma
    chave de gerenciamento; com a chave comum, o limite da chave faz esse papel."""
    request = urllib.request.Request(
        f"{API}/key", headers={"Authorization": f"Bearer {key}"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)["data"]


def describe_credit(status: dict) -> str:
    text = f"Crédito: US$ {status.get('usage') or 0:.2f} gastos pela chave"
    remaining = status.get("limit_remaining")
    if remaining is None:
        return text + "; a chave não tem limite, então o saldo não é conferido."
    return text + f", US$ {remaining:.2f} restantes."


def subcommand(args: list[str]) -> int:
    """Roda um subcomando do experimento num processo próprio."""
    cmd = [sys.executable, "-m", "py_smell_agents.experiment.cli", *args]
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
    """Roda as condições projeto a projeto, na ordem de targets."""
    for project, files in targets.items():
        for condition in CONDITIONS:
            done = complete_files(files, output, condition, repetitions)
            if done == len(files):
                continue
            for attempt in range(RETRIES + 1):
                if attempt:
                    log(
                        f"{project} {condition}: nova tentativa "
                        f"({attempt} de {RETRIES}) em {RETRY_WAIT_S // 60} min"
                    )
                    wait(RETRY_WAIT_S)
                if not _enough_credit(credit, log):
                    log(f"Parado antes de {project} {condition}.")
                    _log_table(targets, output, repetitions, log)
                    return False
                log(f"{project} {condition}: início ({done}/{len(files)} arquivos)")
                started = time.monotonic()
                code = command(
                    [
                        condition,
                        "--projeto",
                        project,
                        "--projetos",
                        str(projects_dir),
                        "--saida",
                        str(output),
                        "--repeticoes",
                        str(repetitions),
                    ]
                )
                done = complete_files(files, output, condition, repetitions)
                minutes = (time.monotonic() - started) / 60
                log(
                    f"{project} {condition}: fim em {minutes:.0f} min, código "
                    f"{code}, {done}/{len(files)} arquivos completos"
                )
                if done == len(files):
                    break
            else:
                log(f"{project} {condition}: ficou incompleto; segue para o próximo")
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
        log(f"Crédito não consultado ({type(e).__name__}: {e}); segue.")
        return True
    log(describe_credit(status))
    remaining = status.get("limit_remaining")
    if remaining is not None and remaining < MIN_CREDIT:
        log(f"O crédito restante está abaixo de US$ {MIN_CREDIT:.2f}.")
        return False
    return True


def _log_table(
    targets: dict[str, list[Target]],
    output: str | Path,
    repetitions: int,
    log: Callable[[str], None],
) -> None:
    log(f"Arquivos com as {repetitions} execuções completas:")
    for line in progress_table(targets, output, repetitions):
        log(line)
