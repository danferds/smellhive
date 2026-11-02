"""MagicNumberAgent: troca o número mágico por uma constante nomeada."""

from py_smell_agents.agents.prompts import Example, SmellPrompt
from py_smell_agents.agents.smell_agent import SmellAgent
from py_smell_agents.contracts import Edit, Occurrence, RefactoringOutput

FINES = '''\
"""Late fees for borrowed books."""

from datetime import date

GRACE_DAYS = 3


def late_fee(due: date, returned: date) -> float:
    days_late = (returned - due).days - GRACE_DAYS
    if days_late <= 0:
        return 0.0
    return min(days_late * 0.25, 20)
'''

TEST_FINES = """\
from datetime import date

from library.fines import late_fee


def test_no_fee_within_grace_days():
    assert late_fee(date(2025, 3, 1), date(2025, 3, 4)) == 0.0


def test_daily_fee_after_grace_days():
    assert late_fee(date(2025, 3, 1), date(2025, 3, 11)) == 1.75


def test_fee_is_capped():
    assert late_fee(date(2025, 1, 1), date(2025, 6, 1)) == 20
"""

EXAMPLE = Example(
    files={
        "library/__init__.py": "",
        "library/fines.py": FINES,
        "tests/__init__.py": "",
        "tests/test_fines.py": TEST_FINES,
    },
    occurrence=Occurrence(
        occurrence_id="Magic number:late_fee:12:0.25",
        smell_type="Magic number",
        file="library/fines.py",
        module="fines",
        class_name="",
        function_name="late_fee",
        line_start=12,
        line_end=12,
        details="Magic number 0.25 used in late_fee.",
    ),
    output=RefactoringOutput(
        plan=(
            "1. DPy reports the literal 0.25 on line 12 of late_fee: the fee "
            "charged per late day.\n"
            "2. Replace Magic Number with Symbolic Constant: define DAILY_FEE = "
            "0.25 at module level, after GRACE_DAYS, and use it on line 12. The "
            "20 on the same line is another occurrence, so it stays.\n"
            "3. No other code changes: the signature of late_fee is the same.\n"
            "4. DAILY_FEE has the same value and type as the literal, so late_fee "
            "returns the same results."
        ),
        edits=[
            Edit(
                file="library/fines.py",
                old_code="GRACE_DAYS = 3\n",
                new_code="GRACE_DAYS = 3\nDAILY_FEE = 0.25\n",
            ),
            Edit(
                file="library/fines.py",
                old_code="    return min(days_late * 0.25, 20)",
                new_code="    return min(days_late * DAILY_FEE, 20)",
            ),
        ],
        justification=(
            "Replaces the magic number 0.25 in late_fee with the module constant "
            "DAILY_FEE, which has the same value."
        ),
    ),
)

PROMPT = SmellPrompt(
    smell_type="Magic number",
    detection=(
        "DPy reports a Magic number for each numeric literal written inside a "
        "function or method, including default parameter values, nested "
        "functions and lambdas. It ignores 0, 1, 0.0 and 1.0, and the minus "
        "sign: -3 is reported as 3. Literals assigned at module level or as "
        "class attributes are not reported, but a constant assigned inside the "
        "function still is. The reported number is in the DPy details and at the "
        "end of the occurrence id."
    ),
    technique=(
        "Apply Replace Magic Number with Symbolic Constant:\n"
        "1. Work out what the number means in this code.\n"
        "2. If a module-level constant with the same value and meaning exists, "
        "use it. Otherwise, define one at module level, next to the other "
        "constants or after the imports, with an UPPER_CASE name that says what "
        "the value means (DAILY_FEE, not ZERO_POINT_25), and assign it the "
        "literal exactly as written: 10 stays 10, not 10.0.\n"
        "3. Replace the literal on the reported line with the constant."
    ),
    rules=(
        "Replace only the reported literal. Other numbers, even on the same line "
        "or with the same value, are separate occurrences: leave them unchanged.",
        "Define the constant above the code that uses it. A default parameter "
        "value stays a default: def f(x, limit=DEFAULT_LIMIT).",
        "Do not define the constant inside the function: DPy would still report it.",
    ),
    example=EXAMPLE,
)


class MagicNumberAgent(SmellAgent):
    prompt = PROMPT
