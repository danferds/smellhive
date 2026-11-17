from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from py_smell_agents import context_tools
from py_smell_agents.context_tools import make_context_tools

PROJECT = Path(__file__).parent / "fixtures" / "smelly_project"


@pytest.fixture(scope="module")
def tools():
    return {t.name: t for t in make_context_tools(PROJECT)}


def test_exposes_the_six_read_only_tools(tools):
    assert set(tools) == {
        "read_function",
        "read_lines",
        "list_symbols",
        "find_references",
        "find_definition",
        "related_tests",
    }


def test_read_function_with_line_numbers(tools):
    result = tools["read_function"].invoke(
        {"file": "orders/service.py", "name": "shipping_cost"}
    )
    assert result.splitlines() == [
        "# orders/service.py:29-32",
        "  29 | def shipping_cost(weight):",
        "  30 |     if weight <= 0:",
        "  31 |         return 0.0",
        "  32 |     return weight * 2.5 + 10",
    ]


def test_read_method_includes_decorator(tools):
    result = tools["read_function"].invoke(
        {"file": "orders/models.py", "name": "Order.total"}
    )
    assert result.splitlines()[1] == "  47 |     @property"


def test_read_lines_clamps_to_file_end(tools):
    result = tools["read_lines"].invoke(
        {"file": "orders/models.py", "start": 48, "end": 999}
    )
    assert result.splitlines()[0] == "# orders/models.py:48-49"


def test_list_symbols(tools):
    result = tools["list_symbols"].invoke({"file": "orders/checkout.py"})
    assert "def checkout(order, weight, coupon=None)  [12-24]" in result


def test_find_callers_across_modules(tools):
    result = tools["find_references"].invoke(
        {"file": "orders/service.py", "name": "create_invoice"}
    )
    assert result.splitlines() == [
        "orders/checkout.py:2: create_invoice,  (import)",
        "orders/checkout.py:14: invoice = create_invoice(",
        "orders/service.py:13: def create_invoice(order_id, customer_name, items, "
        "discount, tax_rate, currency):  (definition)",
        "tests/test_service.py:6: create_invoice,  (import)",
        'tests/test_service.py:22: invoice = create_invoice("P1", "Ana", items, '
        '0.1, 0.2, "BRL")',
    ]


def test_find_uses_of_local_variable(tools):
    result = tools["find_references"].invoke(
        {
            "file": "orders/service.py",
            "name": "accumulated_price_before_any_discount",
            "line": 22,
        }
    )
    assert [line.split(":")[1] for line in result.splitlines()] == ["23", "25", "26"]


def test_name_defined_in_several_scopes_asks_for_the_line(tools):
    result = tools["find_references"].invoke(
        {"file": "orders/service.py", "name": "order"}
    )
    assert "line 53 (has_free_shipping), line 65 (customer_region)" in result
    assert "with the line" in result


def test_find_definition_in_another_module(tools):
    assert tools["find_definition"].invoke({"name": "Order"}) == (
        "orders/models.py:38: class Order:"
    )
    assert tools["find_definition"].invoke({"name": "Order.total"}) == (
        "orders/models.py:48: def total(self):"
    )


def test_simultaneous_lookups_do_not_break_jedi():
    """Chamadas de ferramenta em paralelo, como as que o modelo pede na mesma
    resposta: sem a trava, o canal do Jedi mistura as mensagens."""
    context = context_tools.CodeContext(PROJECT)
    calls = [
        lambda: context.find_definition("Order"),
        lambda: context.find_definition("Order.total"),
        lambda: context.find_references("orders/service.py", "create_invoice"),
    ]
    expected = [call() for call in calls]
    with ThreadPoolExecutor(9) as pool:
        futures = [pool.submit(call) for call in calls * 3]
        results = [future.result(timeout=120) for future in futures]
    assert results == expected * 3


def test_related_tests(tools):
    result = tools["related_tests"].invoke({"file": "orders/service.py"})
    assert result.splitlines() == ["tests/test_checkout.py", "tests/test_service.py"]


@pytest.mark.parametrize(
    ("tool", "args", "message"),
    [
        ("read_lines", {"file": "../pyproject.toml", "start": 1, "end": 2}, "outside"),
        ("list_symbols", {"file": "orders/missing.py"}, "does not exist"),
        ("read_function", {"file": "orders/service.py", "name": "nope"}, "not defined"),
        (
            "find_references",
            {"file": "orders/service.py", "name": "nope"},
            "not defined",
        ),
        ("find_definition", {"name": "nope"}, "No definition"),
        (
            "find_references",
            {"file": "orders/service.py", "name": "35.0"},
            "'35.0' is not a name",
        ),
        ("find_definition", {"name": "weight * 2.5"}, "is not a name"),
    ],
)
def test_errors_are_returned_to_the_agent(tools, tool, args, message):
    assert message in tools[tool].invoke(args)


def test_read_lines_limits_range(tools, monkeypatch):
    monkeypatch.setattr(context_tools, "MAX_LINES", 10)
    args = {"file": "orders/service.py", "start": 1, "end": 11}
    assert "at most 10 lines" in tools["read_lines"].invoke(args)
