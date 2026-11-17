"""CodeContextTools: ferramentas de leitura de código usadas pelos agentes.

Só leem arquivos dentro do repositório. As descrições e respostas ficam em
inglês porque vão para o prompt do LLM.
"""

import ast
import threading
from collections.abc import Iterable
from pathlib import Path

import jedi
from langchain_core.tools import BaseTool, StructuredTool, ToolException

from py_smell_agents.analysis.structural_analyzer import find_definition, outline_module
from py_smell_agents.project_index import SKIP_DIRS, find_related_tests

MAX_LINES = 200
MAX_DEFINITIONS = 20
JEDI_LOCK = threading.Lock()


class CodeContext:
    def __init__(self, repo_root: str | Path):
        self.root = Path(repo_root).resolve()
        self.project = jedi.Project(self.root)

    def read_function(self, file: str, name: str) -> str:
        """Return the current source of a function, method or class, with line numbers.

        Args:
            file: Path relative to the repository root.
            name: Function or class name; use Class.method for methods.
        """
        _check_name(name)
        path = self._path(file)
        node = find_definition(self._parse(path), name)
        if node is None:
            raise ToolException(f"'{name}' is not defined in {file}.")
        first = min([node.lineno, *(d.lineno for d in node.decorator_list)])
        return self._numbered(path, first, node.end_lineno)

    def read_lines(self, file: str, start: int, end: int) -> str:
        """Return lines start..end (inclusive) of a file, with line numbers.

        Args:
            file: Path relative to the repository root.
            start: First line, starting at 1.
            end: Last line.
        """
        path = self._path(file)
        total = len(self._lines(path))
        start, end = max(start, 1), min(end, total)
        if start > end:
            raise ToolException(f"Empty range; {file} has {total} lines.")
        if end - start + 1 > MAX_LINES:
            raise ToolException(f"Read at most {MAX_LINES} lines at a time.")
        return self._numbered(path, start, end)

    def list_symbols(self, file: str) -> str:
        """List the imports, classes, functions and methods of a module, with
        signatures, line ranges and the names each function calls.

        Args:
            file: Path relative to the repository root.
        """
        path = self._path(file)
        self._parse(path)
        return outline_module(self.root, path).render()

    def find_references(self, file: str, name: str, line: int | None = None) -> str:
        """Find every place in the repository that uses a name defined in a file:
        callers of a function, uses of a variable, parameter, class or attribute.
        Uses through untyped objects may be missed.

        Args:
            file: File where the name is defined, relative to the repository root.
            name: Name to look up; use Class.method for methods.
            line: Line near the definition. Required when the name is defined
                in several scopes, such as a parameter of several functions.
        """
        _check_name(name)
        path = self._path(file)
        with JEDI_LOCK:
            references = self._references(path, file, name, line)
        found = []
        for module_path, ref_line, is_definition in references:
            module = self._in_repository(module_path)
            if module is None:
                continue
            code = self._lines(module)[ref_line - 1].strip()
            if ref_line in _import_lines(module):
                mark = "  (import)"
            else:
                mark = "  (definition)" if is_definition else ""
            found.append(f"{self._rel(module)}:{ref_line}: {code}{mark}")
        return "\n".join(sorted(set(found), key=_by_file_and_line))

    def _references(
        self, path: Path, file: str, name: str, line: int | None
    ) -> list[tuple[Path | None, int, bool]]:
        """Onde o nome é usado: (módulo, linha, se é a definição)."""
        qualifier, _, short = name.rpartition(".")
        script = jedi.Script(path=path, project=self.project)
        definitions = [
            d
            for d in script.get_names(all_scopes=True, definitions=True)
            if d.name == short and (not qualifier or d.parent().name == qualifier)
        ]
        if not definitions:
            raise ToolException(f"'{name}' is not defined in {file}.")
        scopes = {d.parent().line: d for d in reversed(definitions)}
        if line is None and len(scopes) > 1:
            where = ", ".join(
                f"line {d.line} ({d.parent().name})"
                for d in sorted(scopes.values(), key=lambda d: d.line)
            )
            raise ToolException(
                f"'{name}' is defined in several scopes of {file}: {where}. "
                "Call find_references again with the line of the one you want."
            )
        target = min(definitions, key=lambda d: abs(d.line - line) if line else 0)
        return [
            (ref.module_path, ref.line, ref.is_definition())
            for ref in script.get_references(target.line, target.column)
        ]

    def find_definition(self, name: str) -> str:
        """Find where a class, function, method or module-level variable is
        defined in the repository, when you do not know its file.

        Args:
            name: Name to look up; use Class.method for methods.
        """
        _check_name(name)
        found = []
        with JEDI_LOCK:
            for d in self.project.search(name):
                module = self._in_repository(d.module_path)
                if module is None or not d.line:
                    continue
                code = self._lines(module)[d.line - 1].strip()
                found.append(f"{self._rel(module)}:{d.line}: {code}")
                if len(found) == MAX_DEFINITIONS:
                    break
        if not found:
            raise ToolException(f"No definition of '{name}' in the repository.")
        return "\n".join(found)

    def related_tests(self, file: str) -> str:
        """List the test files that import a file, directly or indirectly. These
        are the tests run to validate a refactoring of that file.

        Args:
            file: Path relative to the repository root.
        """
        path = self._path(file)
        tests = [self._rel(t) for t in find_related_tests(self.root, [path])]
        return "\n".join(tests) or "No related tests."

    def tools(self) -> list[BaseTool]:
        methods = [
            self.read_function,
            self.read_lines,
            self.list_symbols,
            self.find_references,
            self.find_definition,
            self.related_tests,
        ]
        return [
            StructuredTool.from_function(
                m, parse_docstring=True, handle_tool_error=True
            )
            for m in methods
        ]

    def _path(self, file: str) -> Path:
        path = (self.root / file).resolve()
        if not path.is_relative_to(self.root):
            raise ToolException(f"{file} is outside the repository.")
        if not path.is_file():
            raise ToolException(
                f"File '{file}' does not exist; use a path relative to the "
                "repository root, as in the request."
            )
        return path

    def _in_repository(self, module_path: Path | None) -> Path | None:
        """O módulo, se for um arquivo do repositório."""
        if module_path is None:
            return None
        module = Path(module_path).resolve()
        if not module.is_relative_to(self.root):
            return None
        if SKIP_DIRS.intersection(module.relative_to(self.root).parts):
            return None
        return module

    def _parse(self, path: Path) -> ast.Module:
        try:
            return ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError as e:
            raise ToolException(f"{self._rel(path)} has a syntax error: {e}") from e

    def _lines(self, path: Path) -> list[str]:
        return path.read_text(encoding="utf-8").splitlines()

    def _numbered(self, path: Path, start: int, end: int) -> str:
        body = number_lines(self._lines(path), range(start, end + 1))
        return f"# {self._rel(path)}:{start}-{end}\n{body}"

    def _rel(self, path: Path) -> str:
        return path.resolve().relative_to(self.root).as_posix()


def make_context_tools(repo_root: str | Path) -> list[BaseTool]:
    return CodeContext(repo_root).tools()


def number_lines(lines: list[str], numbers: Iterable[int]) -> str:
    """Linhas no formato mostrado ao agente: '  32 | código'."""
    return "\n".join(f"{n:>4} | {lines[n - 1]}" for n in numbers)


def _check_name(name: str) -> None:
    """Recusa um valor no lugar do nome, como find_references(name='35.0'), com
    uma resposta que não convida a repetir a chamada."""
    if not all(part.isidentifier() for part in name.split(".")):
        raise ToolException(
            f"'{name}' is not a name. This tool looks up identifiers (variables, "
            "functions, classes, attributes), not literal values or expressions. "
            "The code of the occurrence is in the request; use read_lines or "
            "read_function to see more of it."
        )


def _import_lines(path: Path) -> set[int]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError:
        return set()
    return {
        line
        for node in ast.walk(tree)
        if isinstance(node, ast.Import | ast.ImportFrom)
        for line in range(node.lineno, node.end_lineno + 1)
    }


def _by_file_and_line(entry: str) -> tuple[str, int]:
    file, line, _ = entry.split(":", 2)
    return file, int(line)
