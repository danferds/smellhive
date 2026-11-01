import pytest
from helpers import LONG_PARAMS, MAGIC_10, SERVICE
from test_apply_refactoring import refactoring

from py_smell_agents.analysis.smell_detector import detect_occurrences, dpy_path
from py_smell_agents.transformation.apply_refactoring import apply_refactoring
from py_smell_agents.transformation.smell_recheck import occurrence_key, recheck_smell

pytestmark = pytest.mark.skipif(not dpy_path().exists(), reason="DPy não instalado")

MAGIC_FIX = (SERVICE, "weight * 2.5 + 10", "weight * 2.5 + BASE_SHIPPING")
BASE_CONSTANT = (SERVICE, "CENTS = 2\n", "CENTS = 2\nBASE_SHIPPING = 10\n")
RENAME_PARAM = [
    (
        SERVICE,
        "items, discount, tax_rate, currency):",
        "items, discount, tax_rate, currency_code):",
    ),
    (SERVICE, "currency=currency)", "currency=currency_code)"),
]


@pytest.fixture
def before(smelly_copy):
    return detect_occurrences(smelly_copy, SERVICE)


def recheck(project, before, occurrence, *edits):
    assert apply_refactoring(project, refactoring(*edits), occurrence).applied
    return recheck_smell(project, occurrence, before)


def test_key_ignores_line_and_keeps_number():
    assert occurrence_key(MAGIC_10) == ("Magic number", "shipping_cost", "10")
    assert occurrence_key(LONG_PARAMS) == ("Long parameter list", "create_invoice", "")


def test_removed_smell(smelly_copy, before):
    result = recheck(smelly_copy, before, MAGIC_10, BASE_CONSTANT, MAGIC_FIX)
    assert result.removed
    assert result.remaining == []
    assert result.introduced == {}
    ids = [o.occurrence_id for o in result.current]
    assert "Magic number:shipping_cost:33:2.5" in ids  # deslocado uma linha


def test_smell_not_removed(smelly_copy, before):
    result = recheck(smelly_copy, before, LONG_PARAMS, *RENAME_PARAM)
    assert not result.removed
    assert [o.details for o in result.remaining] == [
        "create_invoice has 6 parameters, exceeding the max of 5."
    ]


def test_introduced_smells_are_counted_by_type(smelly_copy, before):
    more_params = "def shipping_cost(weight, a=None, b=None, c=None, d=None, e=None):"
    result = recheck(
        smelly_copy,
        before,
        MAGIC_10,
        BASE_CONSTANT,
        MAGIC_FIX,
        (SERVICE, "def shipping_cost(weight):", more_params),
    )
    assert result.removed
    assert result.introduced == {"Long parameter list": 1}
