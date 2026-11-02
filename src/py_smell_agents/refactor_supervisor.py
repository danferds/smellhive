"""RefactorSupervisor: ordem das ocorrências, agente de cada tipo de smell e
acompanhamento das ocorrências pendentes depois de cada refatoração.
"""

import difflib
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel

from py_smell_agents.agents.base import RefactoringAgent
from py_smell_agents.agents.magic_number import MagicNumberAgent
from py_smell_agents.agents.smell_agent import SmellAgent
from py_smell_agents.config import get_llm
from py_smell_agents.contracts import Occurrence, SmellType
from py_smell_agents.transformation.smell_recheck import occurrence_key

AGENTS: dict[SmellType, type[SmellAgent]] = {
    "Magic number": MagicNumberAgent,
}

# Resolvidos com extração de método, que move código para funções novas.
LAST: tuple[SmellType, ...] = ("Long method", "Complex method")


class TrackedOccurrence(BaseModel):
    original: Occurrence  # da detecção inicial: id e linha dos registros
    current: Occurrence  # a mesma ocorrência na detecção mais recente


def make_agent(
    smell_type: SmellType, repo_root: str | Path, temperature: float
) -> RefactoringAgent:
    return AGENTS[smell_type](get_llm(temperature), repo_root)


def processing_order(occurrences: list[Occurrence]) -> list[Occurrence]:
    """Smells locais primeiro e, por último, Long method e Complex method; em
    cada grupo, na ordem das linhas."""
    return sorted(occurrences, key=lambda o: (o.smell_type in LAST, o.line_start or 0))


def line_mapper(before: str, after: str) -> Callable[[int], int]:
    """Para cada linha do texto antigo, a linha correspondente no novo."""
    old, new = before.splitlines(), after.splitlines()
    blocks = difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes()

    def new_line(line: int) -> int:
        i = line - 1
        for tag, i1, i2, j1, j2 in blocks:
            if i1 <= i < i2:
                if tag == "equal":
                    return j1 + i - i1 + 1
                return min(j1 + i - i1, max(j2 - 1, j1)) + 1  # trecho alterado
        return line + len(new) - len(old)

    return new_line


def follow(
    pending: list[TrackedOccurrence],
    detection: list[Occurrence],
    new_line: Callable[[int], int],
) -> tuple[list[TrackedOccurrence], list[TrackedOccurrence]]:
    """Reencontra as ocorrências pendentes na nova detecção: mesma chave (tipo,
    função e número ou identificador) e a linha mais próxima da prevista.
    Devolve as que continuam, com a posição nova, e as que sumiram."""
    pairs = sorted(
        (abs(new_line(t.current.line_start or 0) - (c.line_start or 0)), i, j)
        for i, t in enumerate(pending)
        for j, c in enumerate(detection)
        if occurrence_key(c) == occurrence_key(t.current)
    )
    matched: dict[int, int] = {}
    used: set[int] = set()
    for _, i, j in pairs:
        if i not in matched and j not in used:
            matched[i] = j
            used.add(j)
    kept = [
        t.model_copy(update={"current": detection[matched[i]]})
        for i, t in enumerate(pending)
        if i in matched
    ]
    removed = [t for i, t in enumerate(pending) if i not in matched]
    return kept, removed
