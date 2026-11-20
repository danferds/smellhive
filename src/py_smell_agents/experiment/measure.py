"""Subcomando medir: os CSVs brutos de cada projeto, em brutos/<projeto>/, com o
mesmo cálculo nas duas condições."""

import csv
import hashlib
import json
import posixpath
import subprocess
import tempfile
from collections import Counter
from collections.abc import Callable
from pathlib import Path

from py_smell_agents.analysis.smell_detector import detect_occurrences
from py_smell_agents.contracts import SMELL_TYPES, Occurrence
from py_smell_agents.experiment.dataset import is_source
from py_smell_agents.experiment.metrics import NAMES, Metrics, measure
from py_smell_agents.experiment.removal import removed_occurrences
from py_smell_agents.experiment.selection import Target, completed_runs, run_number
from py_smell_agents.experiment.tables import write_csv

CONDITIONS = ("multiagente", "opencode")
SUCCESS = ("resolved", "skipped")
KEYS = ("condicao", "projeto", "arquivo", "run")
OCCURRENCE_COLUMNS = (
    *KEYS,
    "occurrence_id",
    "tipo",
    "status",
    "sucesso",
    "removido_por",
    "sintaxe_ok",
    "testes_ok",
    "smell_removido",
    "smell_removido_final",
    "tentativas",
    "motivo",
)
METRIC_COLUMNS = (
    *KEYS,
    "base_commit",
    "commit_final",
    "arquivos_medidos",
    "compila_e_passa_nos_testes",
    "duracao_s",
    "tokens_entrada",
    "tokens_saida",
    *(f"{name}_{when}" for name in NAMES for when in ("antes", "depois")),
)
SMELL_COLUMNS = (*KEYS, "tipo", "antes", "depois")
RAW = {
    "ocorrencias": OCCURRENCE_COLUMNS,
    "metricas": METRIC_COLUMNS,
    "smells": SMELL_COLUMNS,
}


class Detector:
    """O DPy sobre o conteúdo de um arquivo, com cache pelo conteúdo: o
    "antes" é o mesmo em todas as execuções do arquivo."""

    def __init__(self, workdir: Path):
        self.workdir = workdir
        self.cache: dict[tuple[str, str], list[Occurrence]] = {}

    def occurrences(self, file: str, source: str) -> list[Occurrence]:
        digest = hashlib.sha256(source.encode("utf-8")).hexdigest()[:16]
        key = (file, digest)
        if key not in self.cache:
            root = self.workdir / digest
            path = root / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding="utf-8")
            self.cache[key] = detect_occurrences(root, file)
        return self.cache[key]

    def count(self, sources: dict[str, str]) -> Counter:
        return Counter(
            o.smell_type
            for file, source in sources.items()
            for o in self.occurrences(file, source)
        )


def measure_experiment(
    targets: list[Target],
    projects_dir: str | Path,
    output: str | Path,
    log: Callable[[str], None] = print,
) -> list[Path]:
    """Mede as execuções dos arquivos escolhidos e grava os CSVs brutos de cada
    projeto em <saída>/brutos/<projeto>/."""
    by_project = {t.project: {name: [] for name in RAW} for t in targets}
    with tempfile.TemporaryDirectory() as tmp:
        detector = Detector(Path(tmp))
        for target in targets:
            rows = by_project[target.project]
            repo = (Path(projects_dir) / target.project).resolve()
            runs = []
            for condition in CONDITIONS:
                directory = target.runs_dir(output, condition)
                found = completed_runs(directory, target.occurrence_ids)
                if not found:
                    log(f"{condition} {target.project}/{target.file}: sem execuções")
                runs += [(condition, directory, summary) for summary in found]
            files = measured_scope(repo, target.file, [s for _, _, s in runs])
            bases = set()
            for condition, directory, summary in runs:
                keys = {
                    "condicao": condition,
                    "projeto": target.project,
                    "arquivo": target.file,
                    "run": run_number(summary),
                }
                measured = _measure_run(
                    repo, target, directory, summary, keys, detector, files
                )
                bases.add(measured["metricas"][0]["base_commit"])
                for name, new in measured.items():
                    rows[name].extend(new)
            if len(bases) > 1:
                log(
                    f"Atenção: {target.project}/{target.file} tem execuções que "
                    f"partiram de commits diferentes: {', '.join(sorted(bases))}"
                )

    paths = []
    for project, rows in by_project.items():
        folder = Path(output) / "brutos" / project
        paths += [
            write_csv(folder / f"{name}.csv", columns, rows[name])
            for name, columns in RAW.items()
        ]
    return paths


def _measure_run(
    repo: Path,
    target: Target,
    directory: Path,
    summary: dict,
    keys: dict,
    detector: Detector,
    files: list[str],
) -> dict[str, list[dict]]:
    base, head = _commits(repo, summary)
    before = _sources(repo, base, files)
    after = _sources(repo, head, files)

    chosen = [
        o
        for o in detector.occurrences(target.file, before[target.file])
        if o.occurrence_id in target.occurrence_ids
    ]
    final = (
        detector.occurrences(target.file, after[target.file])
        if target.file in after
        else []
    )
    removed = removed_occurrences(
        chosen, detector.occurrences(target.file, before[target.file]), final
    )
    outcomes = _outcomes(directory, run_number(summary))
    occurrences = [
        {
            **keys,
            "occurrence_id": oid,
            "tipo": o.get("smell_type") or oid.split(":", 1)[0],
            "status": o.get("status"),
            "sucesso": o.get("status") in SUCCESS,
            "removido_por": o.get("removed_by"),
            "sintaxe_ok": o.get("syntax_ok"),
            "testes_ok": o.get("tests_ok"),
            "smell_removido": o.get("smell_removed"),
            "smell_removido_final": oid in removed,
            "tentativas": o.get("attempts"),
            "motivo": o.get("reason"),
        }
        for oid in target.occurrence_ids
        for o in [outcomes.get(oid, {})]
    ]

    metrics_before, metrics_after = measure(before.values()), measure(after.values())
    metrics = {
        **keys,
        "base_commit": base,
        "commit_final": head,
        "arquivos_medidos": ";".join(files),
        "compila_e_passa_nos_testes": summary.get("final_valid", True),
        "duracao_s": summary.get("duration_s"),
        "tokens_entrada": (summary.get("tokens") or {}).get("input"),
        "tokens_saida": (summary.get("tokens") or {}).get("output"),
        **_columns(metrics_before, "antes"),
        **_columns(metrics_after, "depois"),
    }

    counts_before, counts_after = detector.count(before), detector.count(after)
    others = (set(counts_before) | set(counts_after)) - set(SMELL_TYPES)
    types = [*SMELL_TYPES, *sorted(others)]
    smells = [
        {**keys, "tipo": t, "antes": counts_before[t], "depois": counts_after[t]}
        for t in types
    ]
    return {"ocorrencias": occurrences, "metricas": [metrics], "smells": smells}


def measured_scope(repo: Path, target_file: str, runs: list[dict]) -> list[str]:
    """Os arquivos medidos em todas as execuções do arquivo-alvo, nas duas
    condições: o alvo e os arquivos de código alterados por alguma execução
    válida. Com o mesmo escopo, o "antes" é o mesmo em todas as execuções."""
    files = set()
    for summary in runs:
        if summary.get("final_valid", True):
            files.update(measured_files(repo, *_commits(repo, summary), target_file))
    files.discard(target_file)
    return [target_file, *sorted(files)]


def _commits(repo: Path, summary: dict) -> tuple[str, str]:
    """O commit de partida e o commit final da execução."""
    head = _git(repo, "rev-parse", summary["branch"]).strip()
    base = summary.get("base_commit") or _git(repo, "merge-base", head, "HEAD").strip()
    return base, head


def measured_files(repo: Path, base: str, head: str, target_file: str) -> list[str]:
    """O arquivo-alvo e os outros arquivos de código alterados entre os dois
    commits, sem os pacotes que um pip install --target deixou no repositório."""
    changed = _git(repo, "diff", "--name-only", "--no-renames", base, head).split()
    installed = installed_files(repo, base, head)
    others = sorted(
        f
        for f in changed
        if f.endswith(".py")
        and f != target_file
        and is_source(Path(f))
        and f not in installed
    )
    return [target_file, *others]


def installed_files(repo: Path, base: str, head: str) -> set[str]:
    """Arquivos listados no RECORD dos *.dist-info adicionados ou alterados: o
    registro do pip de tudo o que ele instalou."""
    records = _git(
        repo,
        "diff",
        "--name-only",
        "--no-renames",
        "--diff-filter=AM",
        base,
        head,
        "--",
        "*.dist-info/RECORD",
    ).splitlines()
    installed = set()
    for record in records:
        root = posixpath.dirname(posixpath.dirname(record))
        content = _git(repo, "show", f"{head}:{record}")
        for row in csv.reader(content.splitlines()):
            if row:
                installed.add(posixpath.normpath(posixpath.join(root, row[0])))
    return installed


def _sources(repo: Path, commit: str, files: list[str]) -> dict[str, str]:
    """Conteúdo dos arquivos no commit; os que não existem nele ficam de fora."""
    sources = {}
    for file in files:
        proc = subprocess.run(
            ["git", "show", f"{commit}:{file}"],
            cwd=repo,
            capture_output=True,
        )
        if proc.returncode == 0:
            sources[file] = proc.stdout.decode("utf-8", errors="replace").replace(
                "\r\n", "\n"
            )
    return sources


def _outcomes(directory: Path, run: int) -> dict[str, dict]:
    path = directory / f"occurrence_outcomes_run-{run}.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    return {
        record["occurrence_id"]: record
        for record in (json.loads(line) for line in lines if line.strip())
    }


def _columns(metrics: Metrics | None, when: str) -> dict:
    values = metrics.as_dict() if metrics else dict.fromkeys(NAMES)
    return {f"{name}_{when}": value for name, value in values.items()}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, check=True
    ).stdout
