import shutil
from pathlib import Path

import pytest

from py_smell_agents.test_runner import broken_tests, find_related_tests, run_tests

FIXTURE = Path(__file__).parent / "fixtures" / "sample_project"


@pytest.fixture
def project(tmp_path):
    return Path(shutil.copytree(FIXTURE, tmp_path / "sample_project"))


def _names(paths):
    return sorted(p.name for p in paths)


def test_finds_tests_that_import_modified_file(project):
    related = find_related_tests(project, ["shop/inventory.py"])
    assert _names(related) == ["test_stock.py"]  # via "from shop import inventory"


def test_finds_tests_that_import_modified_file_indirectly(project):
    # test_stock -> inventory -> pricing
    related = find_related_tests(project, ["shop/pricing.py"])
    assert _names(related) == ["test_pricing.py", "test_stock.py"]


def test_finds_tests_by_naming_convention(project):
    (project / "shop" / "report.py").write_text("X = 1\n")
    (project / "tests" / "test_report.py").write_text("def test_x():\n    pass\n")
    related = find_related_tests(project, ["shop/report.py"])
    assert _names(related) == ["test_report.py"]


def test_modified_test_file_is_included(project):
    related = find_related_tests(project, ["tests/test_unrelated.py"])
    assert _names(related) == ["test_unrelated.py"]


def test_safe_refactoring_breaks_nothing(project):
    tests = find_related_tests(project, ["shop/pricing.py"])
    before = run_tests(project, tests)

    (project / "shop" / "pricing.py").write_text(
        "def total(prices, discount=0):\n"
        "    subtotal = sum(prices)\n"
        "    return subtotal * (1 - discount)\n"
    )
    after = run_tests(project, tests)

    assert before.outcomes["tests.test_pricing::test_known_bug"] == "failed"
    assert not after.passed
    assert broken_tests(before, after) == []


def test_breaking_refactoring_is_detected(project):
    tests = find_related_tests(project, ["shop/pricing.py"])
    before = run_tests(project, tests)

    (project / "shop" / "pricing.py").write_text(
        "def total(prices, discount=0):\n    return sum(prices)\n"
    )
    after = run_tests(project, tests)

    assert broken_tests(before, after) == [
        "tests.test_pricing::test_total_with_discount"
    ]
    assert "test_total_with_discount" in after.output


def test_import_error_breaks_all_tests(project):
    tests = find_related_tests(project, ["shop/pricing.py"])
    before = run_tests(project, tests)

    (project / "shop" / "pricing.py").write_text("def total(prices:\n")
    after = run_tests(project, tests)

    assert broken_tests(before, after) == [
        "tests.test_pricing::test_total",
        "tests.test_pricing::test_total_with_discount",
        "tests.test_stock::test_stock_value",
    ]


def test_no_related_tests(project):
    (project / "shop" / "orphan.py").write_text("X = 1\n")
    tests = find_related_tests(project, ["shop/orphan.py"])
    assert tests == []
    assert run_tests(project, tests).exit_code == 5


def test_smelly_project_service_selects_its_tests_and_passes():
    project = FIXTURE.parent / "smelly_project"
    selected = find_related_tests(project, ["orders/service.py"])
    names = sorted(f.name for f in selected)
    assert names == ["test_checkout.py", "test_service.py"]
    assert run_tests(project, selected).passed
