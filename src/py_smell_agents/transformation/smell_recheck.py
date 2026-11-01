"""SmellRecheck: roda o DPy de novo no arquivo alvo depois da refatoração.

A refatoração desloca as linhas, então a ocorrência é reconhecida por uma
chave sem a linha: tipo do smell, função e, quando houver, o número (Magic
number) ou o identificador (Long identifier). O smell conta como removido se
o número de ocorrências com essa chave diminuiu.
"""

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from py_smell_agents.analysis.smell_detector import MAGIC_NUMBER, detect_occurrences
from py_smell_agents.contracts import Occurrence

IDENTIFIER = re.compile(r"^Identifier'(.+?)' exceeds")


@dataclass(frozen=True)
class SmellRecheck:
    removed: bool
    remaining: list[Occurrence]  # ocorrências com a mesma chave que continuam
    introduced: dict[str, int]  # smells novos no arquivo alvo, por tipo
    current: list[Occurrence]  # detecção completa depois da refatoração


def occurrence_key(occurrence: Occurrence) -> tuple[str, str, str]:
    match = MAGIC_NUMBER.match(occurrence.details) or IDENTIFIER.match(
        occurrence.details
    )
    detail = match.group(1) if match else ""
    return occurrence.smell_type, occurrence.function_name, detail


def recheck_smell(
    repo_root: str | Path, occurrence: Occurrence, before: list[Occurrence]
) -> SmellRecheck:
    """Compara a detecção atual com a de antes da refatoração da ocorrência."""
    current = detect_occurrences(repo_root, occurrence.file)
    key = occurrence_key(occurrence)
    remaining = [o for o in current if occurrence_key(o) == key]
    count_before = sum(occurrence_key(o) == key for o in before)

    expected = Counter(o.smell_type for o in before)
    expected[occurrence.smell_type] -= 1
    after = Counter(o.smell_type for o in current)
    introduced = {t: n - expected[t] for t, n in after.items() if n > expected[t]}
    return SmellRecheck(
        removed=len(remaining) < count_before,
        remaining=remaining,
        introduced=introduced,
        current=current,
    )
