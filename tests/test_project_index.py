import shutil
from pathlib import Path

import pytest

from py_smell_agents.project_index import find_related_tests

FIXTURE = Path(__file__).parent / "fixtures" / "sample_project"


@pytest.fixture
def project(tmp_path):
    return Path(shutil.copytree(FIXTURE, tmp_path / "sample_project"))


def _names(paths):
    return sorted(p.name for p in paths)


def test_finds_tests_that_import_modified_file(project):
    related = find_related_tests(project, ["shop/inventory.py"])
    assert _names(related) == ["test_stock.py"]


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
