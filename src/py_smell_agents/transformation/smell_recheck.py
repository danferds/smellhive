"""SmellRecheck: roda o DPy de novo no arquivo alvo depois da refatoração.

A refatoração desloca as linhas, então a ocorrência é reconhecida por uma
chave sem a linha: tipo do smell, função e, quando houver, o número (Magic
number) ou o identificador (Long identifier). O smell conta como removido se
o número de ocorrências com essa chave diminuiu e o arquivo ficou com uma
ocorrência a menos daquele tipo.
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
    moved: list[Occurrence]  # do mesmo tipo, que surgiram em outro lugar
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
    """Compara a detecção atual com a de antes da refatoração da ocorrência.
    Só conta como removido se o arquivo ficou com um smell a menos daquele
    tipo."""
    current = detect_occurrences(repo_root, occurrence.file)
    key = occurrence_key(occurrence)
    smell_type = occurrence.smell_type
    remaining = [o for o in current if occurrence_key(o) == key]
    count_before = sum(occurrence_key(o) == key for o in before)

    types_before = Counter(o.smell_type for o in before)
    types_after = Counter(o.smell_type for o in current)
    removed = (
        len(remaining) < count_before
        and types_after[smell_type] < types_before[smell_type]
    )
    expected = types_before.copy()
    if removed:
        expected[smell_type] -= 1
    introduced = {t: n - expected[t] for t, n in types_after.items() if n > expected[t]}
    return SmellRecheck(
        removed=removed,
        remaining=remaining,
        moved=_new_of_type(before, current, smell_type),
        introduced=introduced,
        current=current,
    )


def _new_of_type(
    before: list[Occurrence], current: list[Occurrence], smell_type: str
) -> list[Occurrence]:
    """Ocorrências do tipo que não existiam antes (pela chave sem a linha)."""
    left = Counter(occurrence_key(o) for o in before if o.smell_type == smell_type)
    new = []
    for o in current:
        if o.smell_type != smell_type:
            continue
        key = occurrence_key(o)
        if left[key]:
            left[key] -= 1
        else:
            new.append(o)
    return new
