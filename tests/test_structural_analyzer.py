from pathlib import Path

from py_smell_agents.analysis.structural_analyzer import (
    analyze_structure,
    outline_module,
)

PROJECT = Path(__file__).parent / "fixtures" / "smelly_project"


def test_analyze_structure_of_target_file():
    structure = analyze_structure(PROJECT, "orders/service.py")
    assert structure.target_file == "orders/service.py"
    assert structure.importers == ["orders/checkout.py", "tests/test_service.py"]
    assert structure.related_tests == [
        "tests/test_checkout.py",
        "tests/test_service.py",
    ]

    outline = structure.outline
    assert [s.name for s in outline.symbols][:3] == [
        "create_invoice",
        "items_subtotal",
        "shipping_cost",
    ]
    invoice = outline.symbol("create_invoice")
    assert invoice.signature == (
        "def create_invoice(order_id, customer_name, items, discount, tax_rate, "
        "currency)"
    )
    assert (invoice.line_start, invoice.line_end) == (13, 19)
    assert invoice.calls == ["sum", "round", "invoice.update"]


def test_symbol_at_returns_function_containing_line():
    outline = outline_module(PROJECT, "orders/service.py")
    assert outline.symbol_at(22).name == "items_subtotal"
    assert outline.symbol_at(100).name == "build_report"
    assert outline.symbol_at(1) is None


def test_outline_includes_classes_methods_and_decorators():
    outline = outline_module(PROJECT, "orders/models.py")
    assert outline.imports == ["from dataclasses import dataclass, field"]
    total = outline.symbol("Order.total")
    assert total.kind == "method"
    assert total.line_start == 47  # linha do @property
    assert outline.symbol("Order").kind == "class"
    assert "    def total(self)  [47-49]  calls: sum" in outline.render()
