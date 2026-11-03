"""LongLambdaAgent: troca o lambda longo por uma função nomeada."""

from py_smell_agents.agents.prompts import Example, SmellPrompt
from py_smell_agents.agents.smell_agent import SmellAgent
from py_smell_agents.contracts import Edit, Occurrence, RefactoringOutput

RANKING = '''\
"""Ranking of the students of a class."""

from dataclasses import dataclass


@dataclass
class Student:
    name: str
    average: float
    absences: int


def ranking(students: list[Student]) -> list[Student]:
    order = lambda student: (-student.average, student.absences, student.name.casefold())
    return sorted(students, key=order)
'''

TEST_RANKING = """\
from school.ranking import Student, ranking


def test_ranking_by_average_absences_and_name():
    students = [
        Student("bia", 8.5, 2),
        Student("Ana", 8.5, 2),
        Student("Caio", 9.0, 5),
        Student("Davi", 8.5, 0),
    ]
    names = [student.name for student in ranking(students)]
    assert names == ["Caio", "Davi", "Ana", "bia"]
"""

EXAMPLE = Example(
    files={
        "school/__init__.py": "",
        "school/ranking.py": RANKING,
        "tests/__init__.py": "",
        "tests/test_ranking.py": TEST_RANKING,
    },
    occurrence=Occurrence(
        occurrence_id="Long Lambda Function:ranking:14",
        smell_type="Long Lambda Function",
        file="school/ranking.py",
        module="ranking",
        class_name="",
        function_name="ranking",
        line_start=14,
        line_end=14,
        details=(
            "A Lambda with 82 chars in ranking exceeds the maximum length of 80 "
            "characters."
        ),
    ),
    output=RefactoringOutput(
        plan=(
            "1. DPy reports the lambda on line 14 of ranking (82 characters): "
            "the sort key of the students.\n"
            "2. Replace the lambda with a named function. It uses only its "
            "parameter, so I will define _ranking_key at module level, before "
            "ranking, returning the same tuple, and pass it to sorted in place "
            "of the variable order.\n"
            "3. No other code changes: the signature of ranking is the same.\n"
            "4. _ranking_key computes the same key as the lambda, so the order of "
            "the students is the same."
        ),
        edits=[
            Edit(
                file="school/ranking.py",
                old_code=(
                    "def ranking(students: list[Student]) -> list[Student]:\n"
                    "    order = lambda student: (-student.average, "
                    "student.absences, student.name.casefold())\n"
                    "    return sorted(students, key=order)"
                ),
                new_code=(
                    "def _ranking_key(student: Student) -> tuple:\n"
                    "    return (-student.average, student.absences, "
                    "student.name.casefold())\n\n\n"
                    "def ranking(students: list[Student]) -> list[Student]:\n"
                    "    return sorted(students, key=_ranking_key)"
                ),
            ),
        ],
        justification=(
            "Replaces the long lambda in ranking with the named function "
            "_ranking_key, which computes the same sort key."
        ),
    ),
)

PROMPT = SmellPrompt(
    smell_type="Long Lambda Function",
    detection=(
        "DPy reports a Long Lambda Function for each lambda, inside a function "
        "or method, whose code has more than 80 characters. It measures the "
        "code with normalized spacing, so line breaks and spaces do not change "
        "the count."
    ),
    technique=(
        "Replace the lambda with a named function:\n"
        "1. Work out what the lambda computes and choose a name that says it "
        "(ranking_key, not helper).\n"
        "2. If the lambda uses only its parameters and module-level names, "
        "define the function at module level, before the function that uses "
        "it, with a leading underscore. If it uses local variables of the "
        "enclosing function, define it with def inside that function, where "
        "the lambda was.\n"
        "3. Use the function's name where the lambda was."
    ),
    rules=(
        "Keep the lambda's parameters, with their default values, and return "
        "its expression unchanged.",
        "Do not just shorten the lambda (shorter names, fewer spaces) or split it "
        "into other lambdas.",
    ),
    example=EXAMPLE,
)


class LongLambdaAgent(SmellAgent):
    prompt = PROMPT
