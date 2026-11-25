"""As execuções do sistema multiagente gravadas em runs/."""

import json
from pathlib import Path

CONDITIONS = ("multiagente", "opencode")


def list_runs(runs_dir: Path) -> list[dict]:
    """Execuções das mais novas para as mais antigas."""
    root = Path(runs_dir).resolve()
    runs = []
    for path in root.rglob("summary_run-*.json"):
        if _opencode(root, path.parent):
            continue
        summary = _json(path)
        if summary is not None:
            runs.append(_info(root, path, summary))
    return sorted(runs, key=lambda r: r["started_at"] or "", reverse=True)


def run_detail(runs_dir: Path, run_id: str) -> dict:
    """Summary, ocorrências, outcomes e tentativas de uma execução."""
    root = Path(runs_dir).resolve()
    directory, n = _locate(root, run_id)
    summary = _json(directory / f"summary_run-{n}.json")
    if summary is None or _opencode(root, directory):
        raise FileNotFoundError(run_id)
    chosen = set(summary.get("occurrence_ids") or [])
    detected = _json(directory / f"smells_detected_run-{n}.json") or {}
    return {
        "info": _info(root, directory / f"summary_run-{n}.json", summary),
        "summary": summary,
        "occurrences": [
            o
            for o in detected.get("occurrences", [])
            if not chosen or o["occurrence_id"] in chosen
        ],
        "outcomes": _jsonl(directory / f"occurrence_outcomes_run-{n}.jsonl"),
        "attempts": _jsonl(directory / f"attempts_run-{n}.jsonl"),
    }


def _info(runs_dir: Path, path: Path, summary: dict) -> dict:
    parts = path.parent.relative_to(runs_dir).parts
    n = int(path.stem.rsplit("-", 1)[1])
    experiment = len(parts) >= 3 and parts[-3] in CONDITIONS
    finished = summary.get("finished_at") is not None
    done = len(_jsonl(path.parent / f"occurrence_outcomes_run-{n}.jsonl"))
    error = (summary.get("error") or "").strip()
    return {
        "id": f"{path.parent.relative_to(runs_dir).as_posix()}/run-{n}",
        "group": "/".join(parts[:-3]) if experiment else "",
        "project": parts[-2] if len(parts) >= 2 else "",
        "module": parts[-1] if parts else "",
        "run": n,
        "target_file": summary.get("target_file", ""),
        "status": summary.get("status", "incomplete") if finished else "running",
        "outcomes": summary.get("outcomes") or {},
        "done": done,
        "total": len(summary.get("occurrence_ids") or []) or None,
        "model": summary.get("model", ""),
        "started_at": summary.get("started_at"),
        "duration_s": summary.get("duration_s"),
        "error": error.splitlines()[-1] if error else None,
    }


def _opencode(root: Path, directory: Path) -> bool:
    parts = directory.relative_to(root).parts
    return len(parts) >= 3 and parts[-3] == "opencode"


def _locate(root: Path, run_id: str) -> tuple[Path, int]:
    """Pasta e número da execução, sem sair de runs/."""
    folder, _, name = run_id.rpartition("/")
    if not name.startswith("run-") or not name[4:].isdigit():
        raise ValueError(run_id)
    directory = (root / folder).resolve()
    if not directory.is_relative_to(root):
        raise ValueError(run_id)
    return directory, int(name[4:])


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _jsonl(path: Path) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    records = []
    for line in text.splitlines():
        try:
            records.append(json.loads(line))
        except ValueError:
            continue
    return records
