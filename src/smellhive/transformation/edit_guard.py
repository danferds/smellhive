"""Proteção dos testes do projeto alvo contra edições do agente.

O agente pode editar arquivos de teste (por exemplo, para atualizar chamadas de
uma função cuja assinatura mudou), mas não pode mudar o que os testes
verificam. A edição é recusada se remover ou renomear funções de teste,
diminuir o número de asserções, adicionar skip/xfail, ou remover ou alterar
valores literais das funções de teste.
"""

import ast
from collections import Counter

FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef
SKIP_NAMES = {"skip", "skipif", "xfail", "importorskip", "skipTest"}


def weakened_tests(before: str, after: str) -> list[str]:
    """Problemas encontrados ao comparar um arquivo de teste antes e depois da
    edição. As mensagens vão para o agente."""
    try:
        old_tree, new_tree = ast.parse(before), ast.parse(after)
    except SyntaxError:
        return []
    old_tests, new_tests = _tests(old_tree), _tests(new_tree)

    problems = []
    for name, old in old_tests.items():
        new = new_tests.get(name)
        if new is None:
            problems.append(f"test {name} was removed or renamed")
            continue
        old_count, new_count = _assertions(old), _assertions(new)
        if new_count < old_count:
            problems.append(
                f"test {name} has fewer assertions ({old_count} -> {new_count})"
            )
        if lost := _literals(old) - _literals(new):
            values = ", ".join(repr(v) for _, v in sorted(lost, key=str))
            problems.append(f"test {name} lost or changed the values {values}")
    if _skips(new_tree) > _skips(old_tree):
        problems.append("a skip or xfail was added")
    return problems


def _tests(tree: ast.Module) -> dict[str, FunctionNode]:
    tests = {}
    for node in tree.body:
        if isinstance(node, FunctionNode) and node.name.startswith("test"):
            tests[node.name] = node
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for item in node.body:
                if isinstance(item, FunctionNode) and item.name.startswith("test"):
                    tests[f"{node.name}.{item.name}"] = item
    return tests


def _assertions(function: FunctionNode) -> int:
    """asserts, pytest.raises/warns e self.assert* do unittest."""
    count = 0
    for node in ast.walk(function):
        if isinstance(node, ast.Assert):
            count += 1
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            attr = node.func.attr
            count += attr in ("raises", "warns") or attr.startswith("assert")
    return count


def _literals(function: FunctionNode) -> Counter:
    first = function.body[0]
    docstring = first.value if ast.get_docstring(function) is not None else None
    return Counter(
        (type(node.value).__name__, node.value)
        for node in ast.walk(function)
        if isinstance(node, ast.Constant) and node is not docstring
    )


def _skips(tree: ast.Module) -> int:
    return sum(
        (isinstance(node, ast.Attribute) and node.attr in SKIP_NAMES)
        or (isinstance(node, ast.Name) and node.id in SKIP_NAMES)
        for node in ast.walk(tree)
    )
