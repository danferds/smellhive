"""Python files of a project, the import graph between them and the tests related
to each file."""

import ast
from collections import defaultdict
from pathlib import Path

SKIP_DIRS = {".git", ".venv", "venv", "env", "build", "dist", "node_modules"}


def find_related_tests(
    project_root: str | Path, modified_files: list[str | Path]
) -> list[Path]:
    """Return the test files affected by the modified files.

    A file is affected if it was modified or if it imports a modified file,
    directly or indirectly.
    """
    return TestIndex(project_root).related(modified_files)


class TestIndex:
    """The project's import graph, to find the related tests of many files."""

    __test__ = False

    def __init__(self, project_root: str | Path):
        self.root = Path(project_root).resolve()
        self.sources = python_files(self.root)
        self.reverse = importers(self.root, self.sources)

    def related(self, modified_files: list[str | Path]) -> list[Path]:
        modified = {resolve_path(self.root, f) for f in modified_files}
        affected = _closure(self.reverse, modified)
        stems = {f.stem for f in affected}
        return [
            f
            for f in self.sources
            if is_test_file(f) and (f in affected or tested_stem(f) in stems)
        ]


def resolve_path(root: Path, path: str | Path) -> Path:
    path = Path(path)
    return (path if path.is_absolute() else root / path).resolve()


def python_files(root: Path) -> list[Path]:
    return sorted(
        p
        for p in root.rglob("*.py")
        if not SKIP_DIRS.intersection(p.relative_to(root).parts)
    )


def is_test_file(file: Path) -> bool:
    return file.name.startswith("test_") or file.stem.endswith("_test")


def tested_stem(test_file: Path) -> str:
    return test_file.stem.removeprefix("test_").removesuffix("_test")


def importers(root: Path, sources: list[Path]) -> dict[Path, set[Path]]:
    """Map each file to the files that import it directly."""
    by_module = defaultdict(set)
    for file in sources:
        for name in module_names(root, file):
            by_module[name].add(file)

    result = defaultdict(set)
    for file in sources:
        for imported in imports_of(root, file):
            parts = imported.split(".")
            for i in range(len(parts), 0, -1):
                for target in by_module.get(".".join(parts[:i]), ()):
                    result[target].add(file)
    return result


def dependents(root: Path, sources: list[Path], modified: set[Path]) -> set[Path]:
    """The modified files plus all the files that import them, directly or
    indirectly."""
    return _closure(importers(root, sources), modified)


def _closure(reverse: dict[Path, set[Path]], modified: set[Path]) -> set[Path]:
    affected, pending = set(modified), list(modified)
    while pending:
        for file in reverse[pending.pop()] - affected:
            affected.add(file)
            pending.append(file)
    return affected


def module_names(root: Path, file: Path) -> set[str]:
    """Names by which the file can be imported."""
    parts = list(file.relative_to(root).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return {".".join(parts[i:]) for i in range(len(parts))}


def imports_of(root: Path, file: Path) -> set[str]:
    try:
        tree = ast.parse(file.read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError):
        return set()

    package = list(file.relative_to(root).parent.parts)
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parent = package[: len(package) - node.level + 1]
                base = ".".join([*parent, base] if base else parent)
            if base:
                names.add(base)
            names.update(f"{base}.{alias.name}".strip(".") for alias in node.names)
    return names
