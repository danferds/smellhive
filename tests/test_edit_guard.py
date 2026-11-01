from py_smell_agents.transformation.edit_guard import weakened_tests

BEFORE = '''
import pytest


def test_total():
    """Soma dos itens."""
    assert total([1, 2]) == 3
    with pytest.raises(ValueError):
        total(None)


class TestReport:
    def test_empty(self):
        self.assertEqual(report([]), {})
'''


def check(after):
    return weakened_tests(BEFORE, after)


def test_same_code_is_fine():
    assert check(BEFORE) == []


def test_changing_calls_and_docstring_is_fine():
    after = BEFORE.replace("total([1, 2])", "total(Items([1, 2]))").replace(
        "Soma dos itens.", "Soma."
    )
    assert check(after) == []


def test_removed_or_renamed_test():
    assert check(BEFORE.replace("def test_empty", "def test_vazio")) == [
        "test TestReport.test_empty was removed or renamed"
    ]


def test_fewer_assertions():
    after = BEFORE.replace(
        "    with pytest.raises(ValueError):\n        total(None)\n", ""
    )
    assert "test test_total has fewer assertions (2 -> 1)" in check(after)


def test_changed_expected_value():
    assert check(BEFORE.replace("== 3", "== 4")) == [
        "test test_total lost or changed the values 3"
    ]


def test_added_skip():
    after = BEFORE.replace("def test_total", "@pytest.mark.skip\ndef test_total")
    assert check(after) == ["a skip or xfail was added"]


def test_syntax_error_is_left_to_syntax_check():
    assert check("def test_total(:\n") == []
