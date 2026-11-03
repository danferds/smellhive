"""ComplexConditionalAgent: decompõe a condição em partes com nome."""

from py_smell_agents.agents.prompts import Example, SmellPrompt
from py_smell_agents.agents.smell_agent import SmellAgent
from py_smell_agents.contracts import Edit, Occurrence, RefactoringOutput

LOANS = '''\
"""Rules for renewing library loans."""

MAX_RENEWALS = 2


def can_renew(loan, member):
    if member.active and not member.banned and loan.renewals < MAX_RENEWALS and not loan.held:
        return True
    return False
'''

TEST_LOANS = """\
from types import SimpleNamespace

from library.loans import can_renew


def member(active=True, banned=False):
    return SimpleNamespace(active=active, banned=banned)


def loan(renewals=0, held=False):
    return SimpleNamespace(renewals=renewals, held=held)


def test_can_renew():
    assert can_renew(loan(), member())
    assert not can_renew(loan(), member(active=False))
    assert not can_renew(loan(), member(banned=True))
    assert not can_renew(loan(renewals=2), member())
    assert not can_renew(loan(held=True), member())
"""

EXAMPLE = Example(
    files={
        "library/__init__.py": "",
        "library/loans.py": LOANS,
        "tests/__init__.py": "",
        "tests/test_loans.py": TEST_LOANS,
    },
    occurrence=Occurrence(
        occurrence_id="Complex conditional:can_renew:7",
        smell_type="Complex conditional",
        file="library/loans.py",
        module="loans",
        class_name="",
        function_name="can_renew",
        line_start=7,
        line_end=7,
        details=(
            "A conditional in can_renew has 3 conditions, more than the "
            "recommended 2 conditions."
        ),
    ),
    output=RefactoringOutput(
        plan=(
            "1. DPy reports the if condition on line 7 of can_renew: it has 3 "
            "and operators.\n"
            "2. Decompose Conditional: the first two operands say whether the "
            "member may borrow and the last two whether the loan may be renewed. "
            "I will assign them to member_ok and loan_ok, with one operator "
            "each, and test member_ok and loan_ok in the if.\n"
            "3. No other code changes.\n"
            "4. The logic is the same. loan_ok is now computed even when the "
            "member may not borrow, but it only reads attributes, which has no "
            "side effects, so can_renew returns the same results."
        ),
        edits=[
            Edit(
                file="library/loans.py",
                old_code=(
                    "    if member.active and not member.banned and loan.renewals "
                    "< MAX_RENEWALS and not loan.held:"
                ),
                new_code=(
                    "    member_ok = member.active and not member.banned\n"
                    "    loan_ok = loan.renewals < MAX_RENEWALS and not loan.held\n"
                    "    if member_ok and loan_ok:"
                ),
            ),
        ],
        justification=(
            "Decomposes the condition of can_renew into member_ok and loan_ok, "
            "which name the two rules it checks."
        ),
    ),
)

PROMPT = SmellPrompt(
    smell_type="Complex conditional",
    detection=(
        "DPy reports a Complex conditional for each if, elif or while condition, "
        "in a function or method, with more than 2 and/or operators: a and b "
        "and c has 2, a and b or c and not d has 3. The occurrence line is the "
        "line of the condition."
    ),
    technique=(
        "Apply Decompose Conditional to split the condition into named parts:\n"
        "1. Find the groups of operands that express one idea (the member may "
        "borrow, the loan may be renewed).\n"
        "2. Give each group a name: a local variable assigned before the "
        "condition, or a small function when the group calls code with side "
        "effects, may raise, or must only run when an earlier part allows it "
        "(and/or stop early).\n"
        "3. Rewrite the condition with the names, so that the condition and "
        "every new expression have at most 2 and/or operators."
    ),
    rules=(
        "Keep the logic: the same precedence of and/or, the same negations, and "
        "parts that call code, raise or depend on an earlier part still run only "
        "when they did before.",
        "Do not move the whole condition, unchanged, into a variable, a return "
        "statement or one function: split it into named parts.",
    ),
    example=EXAMPLE,
)


class ComplexConditionalAgent(SmellAgent):
    prompt = PROMPT
