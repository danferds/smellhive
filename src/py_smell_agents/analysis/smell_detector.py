"""Detecção de code smells com o DPy.

Ferramenta: https://doi.org/10.5281/zenodo.14283946
A configuração em config/dpy_config.json habilita apenas os implementation
smells, com os limiares padrão da ferramenta.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from py_smell_agents.contracts import Occurrence, SmellReport

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DPY_CONFIG = PROJECT_ROOT / "config" / "dpy_config.json"
DEFAULT_DPY_PATH = (
    PROJECT_ROOT / "tools" / "DPy" / ("DPy.exe" if os.name == "nt" else "DPy")
)
SMELLS_DETECTED = "smells_detected.json"
MODULE_SCOPE = "<module>"
MAGIC_NUMBER = re.compile(r"^Magic number (.+?) used in ")


@dataclass(frozen=True)
class Smell:
    smell: str
    file: str
    module: str
    class_name: str
    function: str
    line_start: int | None
    line_end: int | None
    details: str


def dpy_path() -> Path:
    return Path(os.getenv("DPY_PATH") or DEFAULT_DPY_PATH)


def detect_smells(target: str | Path) -> list[Smell]:
    """Roda o DPy sobre um arquivo ou diretório Python e retorna os smells."""
    target = Path(target).resolve()
    if not target.exists():
        raise FileNotFoundError(target)
    exe = dpy_path()
    if not exe.exists():
        raise FileNotFoundError(
            f"DPy não encontrado em {exe}. Instale com: uv run scripts/install_dpy.py"
        )

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        if target.is_file():
            input_dir = tmp / "input"
            input_dir.mkdir()
            shutil.copy2(target, input_dir / target.name)
        else:
            input_dir = target
        output_dir = tmp / "output"

        subprocess.run(
            [
                str(exe),
                "analyze",
                "-i",
                str(input_dir),
                "-o",
                str(output_dir),
                "-c",
                str(DPY_CONFIG),
            ],
            check=True,
            capture_output=True,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )

        reports = list(output_dir.glob("*_implementation_smells.json"))
        if not reports:
            raise RuntimeError(f"DPy não gerou relatório em {output_dir}")
        rows = json.loads(reports[0].read_text(encoding="utf-8"))

    smells = [_to_smell(row) for row in rows]
    if target.is_file():
        smells = [Smell(**{**s.__dict__, "file": str(target)}) for s in smells]
    return smells


def detect_occurrences(
    repo_root: str | Path, target_file: str | Path
) -> list[Occurrence]:
    """Detecta os smells do arquivo alvo e atribui um occurrence_id a cada um.

    O id segue o formato smell_type:function_name:line. Em Magic number, o
    número entra no final, e um sufixo #n desempata ids que ainda se repetem.
    """
    root = Path(repo_root).resolve()
    rel = _relative(root, target_file)
    smells = sorted(
        detect_smells(root / rel),
        key=lambda s: (s.line_start or 0, s.smell, s.function, s.details),
    )

    seen: Counter[str] = Counter()
    occurrences = []
    for s in smells:
        function = s.function or MODULE_SCOPE
        base = f"{s.smell}:{function}:{s.line_start}"
        if match := MAGIC_NUMBER.match(s.details):
            base += f":{match.group(1)}"
        seen[base] += 1
        occurrence_id = base if seen[base] == 1 else f"{base}#{seen[base]}"
        occurrences.append(
            Occurrence(
                occurrence_id=occurrence_id,
                smell_type=s.smell,
                file=rel,
                module=s.module,
                class_name=s.class_name,
                function_name=function,
                line_start=s.line_start,
                line_end=s.line_end,
                details=s.details,
            )
        )
    return occurrences


def run_smell_detector(
    repo_root: str | Path, target_file: str | Path, run_dir: str | Path
) -> SmellReport:
    """Nó SmellDetector: detecta as ocorrências e grava o smells_detected.json."""
    occurrences = detect_occurrences(repo_root, target_file)
    report = SmellReport(
        target_file=_relative(Path(repo_root).resolve(), target_file),
        counts=dict(Counter(o.smell_type for o in occurrences)),
        occurrences=occurrences,
    )
    out = Path(run_dir) / SMELLS_DETECTED
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return report


def _relative(root: Path, target_file: str | Path) -> str:
    return (root / target_file).resolve().relative_to(root).as_posix()


def _to_smell(row: dict) -> Smell:
    line_start, line_end = _parse_lines(row.get("Line no", ""))
    return Smell(
        smell=row["Smell"],
        file=row["File"],
        module=row["Module"],
        class_name=row["Class"],
        function=row["Function/Method"],
        line_start=line_start,
        line_end=line_end,
        details=row["Details"],
    )


def _parse_lines(value: str) -> tuple[int | None, int | None]:
    """Converte "15" em (15, 15) e "1 - 15" (smells de método) em (1, 15)."""
    parts = [p.strip() for p in str(value).split("-")]
    if not all(p.isdigit() for p in parts) or len(parts) > 2:
        return None, None
    return int(parts[0]), int(parts[-1])
