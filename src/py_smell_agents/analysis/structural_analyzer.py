"""StructuralAnalyzer: estrutura do arquivo alvo e sua posição no projeto (AST)."""

import ast
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from py_smell_agents.project_index import (
    find_related_tests,
    importers,
    python_files,
    resolve_path,
)

FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef


class Symbol(BaseModel):
    name: str
    kind: Literal["class", "function", "method"]
    signature: str
    line_start: int
    line_end: int
    calls: list[str] = []


class ModuleOutline(BaseModel):
    file: str
    imports: list[str]
    symbols: list[Symbol]

    def symbol(self, name: str) -> Symbol | None:
        return next((s for s in self.symbols if s.name == name), None)

    def symbol_at(self, line: int) -> Symbol | None:
        """Função ou método mais interno que contém a linha."""
        containing = [
            s
            for s in self.symbols
            if s.kind != "class" and s.line_start <= line <= s.line_end
        ]
        return min(containing, key=lambda s: s.line_end - s.line_start, default=None)

    def render(self) -> str:
        lines = [self.file]
        if self.imports:
            lines.append("imports: " + ", ".join(self.imports))
        for s in self.symbols:
            indent = "  " * (s.name.count(".") + 1)
            text = f"{indent}{s.signature}  [{s.line_start}-{s.line_end}]"
            if s.calls:
                text += "  calls: " + ", ".join(s.calls)
            lines.append(text)
        return "\n".join(lines)


class ProjectStructure(BaseModel):
    target_file: str
    outline: ModuleOutline
    importers: list[str]  # arquivos que importam o alvo diretamente
    related_tests: list[str]


def analyze_structure(
    repo_root: str | Path, target_file: str | Path
) -> ProjectStructure:
    root = Path(repo_root).resolve()
    target = resolve_path(root, target_file)
    sources = python_files(root)
    return ProjectStructure(
        target_file=_rel(root, target),
        outline=outline_module(root, target),
        importers=sorted(_rel(root, f) for f in importers(root, sources)[target]),
        related_tests=[_rel(root, f) for f in find_related_tests(root, [target])],
    )


def outline_module(repo_root: str | Path, file: str | Path) -> ModuleOutline:
    root = Path(repo_root).resolve()
    path = resolve_path(root, file)
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imports = []
    for node in tree.body:
        if isinstance(node, ast.Import | ast.ImportFrom):
            imports.append(ast.unparse(node))
    return ModuleOutline(
        file=_rel(root, path), imports=imports, symbols=list(_symbols(tree.body))
    )


def find_definition(tree: ast.Module, name: str) -> ast.AST | None:
    """Localiza uma função, método ou classe pelo nome qualificado."""
    body = tree.body
    node = None
    for part in name.split("."):
        node = next(
            (
                n
                for n in body
                if isinstance(n, FunctionNode | ast.ClassDef) and n.name == part
            ),
            None,
        )
        if node is None:
            return None
        body = node.body
    return node


def _symbols(body: list[ast.stmt], prefix: str = "", in_class: bool = False):
    for node in body:
        if isinstance(node, ast.ClassDef):
            bases = ", ".join(ast.unparse(b) for b in node.bases)
            signature = f"class {node.name}({bases})" if bases else f"class {node.name}"
            yield _symbol(node, prefix, "class", signature)
            yield from _symbols(node.body, f"{prefix}{node.name}.", in_class=True)
        elif isinstance(node, FunctionNode):
            keyword = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
            signature = f"{keyword} {node.name}({ast.unparse(node.args)})"
            if node.returns:
                signature += f" -> {ast.unparse(node.returns)}"
            kind = "method" if in_class else "function"
            yield _symbol(node, prefix, kind, signature, _calls(node))
            yield from _symbols(node.body, f"{prefix}{node.name}.")


def _symbol(node, prefix, kind, signature, calls=()) -> Symbol:
    first = min([node.lineno, *(d.lineno for d in node.decorator_list)])
    return Symbol(
        name=prefix + node.name,
        kind=kind,
        signature=signature,
        line_start=first,
        line_end=node.end_lineno,
        calls=list(calls),
    )


def _calls(function: FunctionNode) -> list[str]:
    """Nomes chamados no corpo da função, sem entrar em funções aninhadas."""
    calls = []
    pending = list(function.body)
    while pending:
        node = pending.pop()
        if isinstance(node, FunctionNode | ast.ClassDef):
            continue
        if isinstance(node, ast.Call):
            calls.append((node.lineno, node.col_offset, ast.unparse(node.func)))
        pending.extend(ast.iter_child_nodes(node))
    return list(dict.fromkeys(name for *_, name in sorted(calls)))


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()
