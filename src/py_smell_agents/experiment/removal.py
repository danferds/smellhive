"""Quais das ocorrências escolhidas sumiram entre duas detecções do DPy, com a
regra da rechecagem do sistema aplicada a todas de uma vez.
"""

from collections import Counter

from py_smell_agents.contracts import Occurrence
from py_smell_agents.transformation.smell_recheck import occurrence_key


def removed_occurrences(
    chosen: list[Occurrence], before: list[Occurrence], after: list[Occurrence]
) -> set[str]:
    """occurrence_ids das escolhidas cujo smell sumiu."""
    keys_before = Counter(occurrence_key(o) for o in before)
    keys_after = Counter(occurrence_key(o) for o in after)
    disappeared = {k: n - keys_after[k] for k, n in keys_before.items()}
    types_before = Counter(o.smell_type for o in before)
    types_after = Counter(o.smell_type for o in after)
    fewer = {t: n - types_after[t] for t, n in types_before.items()}

    removed = set()
    for o in sorted(chosen, key=lambda o: (o.line_start or 0, o.occurrence_id)):
        key = occurrence_key(o)
        if disappeared.get(key, 0) > 0 and fewer.get(o.smell_type, 0) > 0:
            disappeared[key] -= 1
            fewer[o.smell_type] -= 1
            removed.add(o.occurrence_id)
    return removed
