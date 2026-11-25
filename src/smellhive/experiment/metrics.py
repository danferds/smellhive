"""As 6 métricas estruturais, calculadas sobre o código de um ou mais arquivos,
do mesmo jeito nas duas condições.

- cc: média da complexidade ciclomática que o Radon dá a cada função, método e
  função aninhada; as classes não entram.
- func_len: média das linhas de código das funções. Os limites de cada função
  vêm do ast; não contam linhas em branco, comentários nem docstrings.
- hal_vol e hal_eff: somas dos totais de Halstead de cada arquivo (Radon).
- hal_diff: Effort / Volume do conjunto, que é a média das dificuldades
  ponderada pelo volume; com um arquivo só, é a Difficulty dele.
- loc: soma do SLOC (Radon).
"""

import ast
import io
import statistics
import tokenize
from collections.abc import Iterable
from dataclasses import asdict, dataclass

from radon.complexity import cc_visit
from radon.metrics import h_visit
from radon.raw import analyze
from radon.visitors import Class

NAMES = ("cc", "func_len", "hal_vol", "hal_eff", "hal_diff", "loc")
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
WITH_DOCSTRING = (ast.Module, ast.ClassDef, *FUNCTIONS)
NOT_CODE = {
    tokenize.COMMENT,
    tokenize.NL,
    tokenize.NEWLINE,
    tokenize.INDENT,
    tokenize.DEDENT,
    tokenize.ENDMARKER,
}


@dataclass(frozen=True)
class Metrics:
    cc: float | None
    func_len: float | None
    hal_vol: float
    hal_eff: float
    hal_diff: float
    loc: int

    def as_dict(self) -> dict:
        return asdict(self)


def measure(sources: Iterable[str]) -> Metrics | None:
    """Métricas do conjunto de arquivos; None se algum não compila."""
    complexities, lengths = [], []
    volume = effort = 0.0
    loc = 0
    for source in sources:
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return None
        complexities += function_complexities(source)
        lengths += function_lengths(source, tree)
        total = h_visit(source).total
        volume += total.volume
        effort += total.effort
        loc += analyze(source).sloc
    return Metrics(
        cc=_mean(complexities),
        func_len=_mean(lengths),
        hal_vol=volume,
        hal_eff=effort,
        hal_diff=effort / volume if volume else 0.0,
        loc=loc,
    )


def function_complexities(source: str) -> list[int]:
    """Complexidade de cada função, método e função aninhada, uma vez cada."""
    found: dict[int, int] = {}

    def add(block) -> None:
        if isinstance(block, Class):
            for inner in (*block.methods, *getattr(block, "inner_classes", ())):
                add(inner)
            return
        if block.lineno in found:
            return
        found[block.lineno] = block.complexity
        for inner in getattr(block, "closures", ()):
            add(inner)

    for block in cc_visit(source):
        add(block)
    return list(found.values())


def function_lengths(source: str, tree: ast.Module | None = None) -> list[int]:
    """Linhas de código de cada função, do def à última linha."""
    tree = tree or ast.parse(source)
    code = set()
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type not in NOT_CODE:
            code.update(range(token.start[0], token.end[0] + 1))
    code -= _docstring_lines(tree)
    return [
        sum(1 for line in range(node.lineno, node.end_lineno + 1) if line in code)
        for node in ast.walk(tree)
        if isinstance(node, FUNCTIONS)
    ]


def _docstring_lines(tree: ast.Module) -> set[int]:
    lines = set()
    for node in ast.walk(tree):
        if not isinstance(node, WITH_DOCSTRING):
            continue
        if ast.get_docstring(node, clean=False) is not None:
            first = node.body[0]
            lines.update(range(first.lineno, first.end_lineno + 1))
    return lines


def _mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None
