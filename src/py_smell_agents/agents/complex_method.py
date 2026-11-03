"""ComplexMethodAgent: extrai decisões para funções novas (Extract Method)."""

from py_smell_agents.agents.prompts import Example, SmellPrompt
from py_smell_agents.agents.smell_agent import SmellAgent
from py_smell_agents.contracts import Edit, Occurrence, RefactoringOutput

TICKETS = '''\
"""Prices of cinema tickets."""

BASE_PRICE = 30.0
CHILD_AGE = 12
SENIOR_AGE = 65
CHILD_RATE = 0.5
SENIOR_RATE = 0.5
STUDENT_RATE = 0.6
DISCOUNT_DAYS = ("tue", "wed")
DAY_DISCOUNT = 8.0
MIN_PRICE = 10.0
GROUP_SIZE = 10
GROUP_RATE = 0.9
CENTS = 2


def ticket_price(age, student, day, seats):
    price = BASE_PRICE
    if age < CHILD_AGE:
        price *= CHILD_RATE
    elif age >= SENIOR_AGE:
        price *= SENIOR_RATE
    elif student:
        price *= STUDENT_RATE
    if day in DISCOUNT_DAYS:
        price -= DAY_DISCOUNT
    if price < MIN_PRICE:
        price = MIN_PRICE
    total = price * seats
    if seats >= GROUP_SIZE:
        total *= GROUP_RATE
    return round(total, CENTS)
'''

TEST_TICKETS = """\
from cinema.tickets import ticket_price


def test_full_price():
    assert ticket_price(30, False, "sat", 1) == 30.0


def test_child_on_a_discount_day_pays_the_minimum():
    assert ticket_price(8, False, "tue", 2) == 20.0


def test_students_in_a_group():
    assert ticket_price(20, True, "sat", 10) == 162.0
"""

EXAMPLE = Example(
    files={
        "cinema/__init__.py": "",
        "cinema/tickets.py": TICKETS,
        "tests/__init__.py": "",
        "tests/test_tickets.py": TEST_TICKETS,
    },
    occurrence=Occurrence(
        occurrence_id="Complex method:ticket_price:17",
        smell_type="Complex method",
        file="cinema/tickets.py",
        module="tickets",
        class_name="",
        function_name="ticket_price",
        line_start=17,
        line_end=32,
        details=(
            "Method 'ticket_price' has a cyclomatic complexity of 7, exceeding "
            "the max of 6."
        ),
    ),
    output=RefactoringOutput(
        plan=(
            "1. DPy reports ticket_price (lines 17-32): cyclomatic complexity 7, "
            "that is, 1 plus the if, elif and elif on lines 19-24 and the ifs on "
            "lines 25, 27 and 30.\n"
            "2. Extract Method: the if/elif/elif block on lines 19-24 computes "
            "the price for the age group of the customer. I will move it, "
            "unchanged, to the new function _age_price(price, age, student), "
            "defined before ticket_price, which returns the price; ticket_price "
            "starts with price = _age_price(BASE_PRICE, age, student). "
            "ticket_price drops to complexity 4 and _age_price has 4.\n"
            "3. No other code changes: the signature of ticket_price is the "
            "same.\n"
            "4. _age_price runs the same statements on the same price, so "
            "ticket_price returns the same values."
        ),
        edits=[
            Edit(
                file="cinema/tickets.py",
                old_code=(
                    "def ticket_price(age, student, day, seats):\n"
                    "    price = BASE_PRICE\n"
                    "    if age < CHILD_AGE:\n"
                    "        price *= CHILD_RATE\n"
                    "    elif age >= SENIOR_AGE:\n"
                    "        price *= SENIOR_RATE\n"
                    "    elif student:\n"
                    "        price *= STUDENT_RATE\n"
                ),
                new_code=(
                    "def _age_price(price, age, student):\n"
                    "    if age < CHILD_AGE:\n"
                    "        price *= CHILD_RATE\n"
                    "    elif age >= SENIOR_AGE:\n"
                    "        price *= SENIOR_RATE\n"
                    "    elif student:\n"
                    "        price *= STUDENT_RATE\n"
                    "    return price\n\n\n"
                    "def ticket_price(age, student, day, seats):\n"
                    "    price = _age_price(BASE_PRICE, age, student)\n"
                ),
            ),
        ],
        justification=(
            "Extracts the price by age group from ticket_price into _age_price, "
            "lowering its cyclomatic complexity from 7 to 4."
        ),
    ),
)

PROMPT = SmellPrompt(
    smell_type="Complex method",
    detection=(
        "DPy reports a Complex method for each function or method with "
        "cyclomatic complexity over 6. It starts at 1 and adds 1 for each if, "
        "elif, for, while, except and case, and for each and/or in their "
        "conditions; nested functions count toward the enclosing function. The "
        "occurrence lines go from the definition to the end of the function."
    ),
    technique=(
        "Apply Extract Method until the complexity is 6 or less:\n"
        "1. Count the decisions and find a cohesive group of them that computes "
        "one thing (a rate, a validation, the handling of one case).\n"
        "2. Move that group, unchanged, to a new function at module level (or a "
        "method, in a class), defined before the method, with a name that says "
        "what it computes. Pass the values it reads as parameters and return "
        "the values it changes.\n"
        "3. Replace the group with a call to the new function."
    ),
    rules=(
        "Lower the complexity by moving decisions to new functions, not by "
        "rewriting them in another form (early returns, conditional "
        "expressions, comprehensions, and/or expressions, dictionaries of "
        "cases): the method would still make the same decisions.",
        "Do not define the new functions inside the method: nested functions "
        "count toward its complexity.",
        "Each new function must have at most 5 parameters and complexity 6 or less.",
    ),
    example=EXAMPLE,
)


class ComplexMethodAgent(SmellAgent):
    prompt = PROMPT
