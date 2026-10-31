"""Detecção de code smells com o DPy.

Ferramenta: https://doi.org/10.5281/zenodo.14283946
A configuração em config/dpy_config.json habilita apenas os implementation
smells, com os limiares padrão da ferramenta.
"""

import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DPY_CONFIG = PROJECT_ROOT / "config" / "dpy_config.json"
DEFAULT_DPY_PATH = (
    PROJECT_ROOT / "tools" / "DPy" / ("DPy.exe" if os.name == "nt" else "DPy")
)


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
                "-i", str(input_dir),
                "-o", str(output_dir),
                "-c", str(DPY_CONFIG),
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
