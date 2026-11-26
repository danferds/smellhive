"""Reading and writing of the experiment's CSVs."""

import csv
import io
from collections.abc import Iterable, Sequence
from pathlib import Path


def read_csv(path: str | Path, required: Sequence[str] = ()) -> list[dict[str, str]]:
    text = Path(path).read_text(encoding="utf-8-sig")
    header = text.split("\n", 1)[0]
    delimiter = ";" if header.count(";") > header.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    columns = [c.strip() for c in reader.fieldnames or []]
    if missing := [c for c in required if c not in columns]:
        raise ValueError(f"{path}: missing columns {', '.join(missing)}")
    return [
        {k.strip(): (v or "").strip() for k, v in row.items() if k} for row in reader
    ]


def write_csv(path: str | Path, columns: Sequence[str], rows: Iterable[dict]) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(columns), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: _cell(v) for k, v in row.items()})
    return path


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, float):
        return round(value, 6)
    return value
