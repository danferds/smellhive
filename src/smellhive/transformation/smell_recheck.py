"""SmellRecheck: runs DPy again on the target file after the refactoring."""

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from smellhive.analysis.smell_detector import MAGIC_NUMBER, detect_occurrences
from smellhive.contracts import Occurrence

IDENTIFIER = re.compile(r"^Identifier'(.+?)' exceeds")


@dataclass(frozen=True)
class SmellRecheck:
    removed: bool
    remaining: list[Occurrence]  # occurrences with the same key that are still there
    moved: list[Occurrence]  # of the same type, that appeared somewhere else
    introduced: dict[str, int]  # new smells in the target file, by type
    current: list[Occurrence]  # full detection after the refactoring


def occurrence_key(occurrence: Occurrence) -> tuple[str, str, str, str]:
    match = MAGIC_NUMBER.match(occurrence.details) or IDENTIFIER.match(
        occurrence.details
    )
    detail = match.group(1) if match else ""
    o = occurrence
    return o.smell_type, o.class_name, o.function_name, detail


def recheck_smell(
    repo_root: str | Path, occurrence: Occurrence, before: list[Occurrence]
) -> SmellRecheck:
    """Compare the current detection with the one before the occurrence's
    refactoring. The smell only counts as removed if the file ended up with one
    fewer smell of that type."""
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
    """Occurrences of the type that did not exist before (by the key without line)."""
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
