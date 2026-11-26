"""Which of the chosen occurrences disappeared between two DPy detections, with the
system's recheck rule applied to all of them at once.
"""

from collections import Counter

from smellhive.contracts import Occurrence
from smellhive.transformation.smell_recheck import occurrence_key


def removed_occurrences(
    chosen: list[Occurrence], before: list[Occurrence], after: list[Occurrence]
) -> set[str]:
    """occurrence_ids of the chosen occurrences whose smell disappeared."""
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
