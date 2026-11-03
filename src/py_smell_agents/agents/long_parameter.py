"""LongParameterAgent: agrupa parâmetros num objeto e atualiza os chamadores."""

from py_smell_agents.agents.prompts import Example, SmellPrompt
from py_smell_agents.agents.smell_agent import SmellAgent
from py_smell_agents.contracts import Edit, Occurrence, RefactoringOutput

TIMETABLE = '''\
"""Timetable of a school."""


def schedule_class(course, teacher, room, weekday, start, end):
    if end <= start:
        raise ValueError("A class must end after it starts.")
    time = f"{weekday} {start}-{end}"
    return {"course": course, "teacher": teacher, "room": room, "time": time}
'''

TEST_TIMETABLE = """\
import pytest

from school.timetable import schedule_class


def test_schedule_class():
    entry = schedule_class("Math", "Ana", "B12", "mon", 8, 10)
    assert entry["time"] == "mon 8-10"
    assert entry["room"] == "B12"


def test_class_must_end_after_it_starts():
    with pytest.raises(ValueError):
        schedule_class("Math", "Ana", "B12", "mon", 10, 8)
"""

EXAMPLE = Example(
    files={
        "school/__init__.py": "",
        "school/timetable.py": TIMETABLE,
        "tests/__init__.py": "",
        "tests/test_timetable.py": TEST_TIMETABLE,
    },
    occurrence=Occurrence(
        occurrence_id="Long parameter list:schedule_class:4",
        smell_type="Long parameter list",
        file="school/timetable.py",
        module="timetable",
        class_name="",
        function_name="schedule_class",
        line_start=4,
        line_end=8,
        details="schedule_class has 6 parameters, exceeding the max of 5.",
    ),
    output=RefactoringOutput(
        plan=(
            "1. DPy reports schedule_class (lines 4-8): 6 parameters.\n"
            "2. Introduce Parameter Object: weekday, start and end say when the "
            "class happens and are always passed together. I will group them in "
            "a frozen dataclass TimeSlot, defined before the function, and "
            "replace them with the parameter slot.\n"
            "3. find_references shows two calls, both in tests/test_timetable.py: "
            "they will pass TimeSlot(weekday, start, end) with the same values, "
            "and the test will import TimeSlot.\n"
            "4. schedule_class reads the same values from slot, so it returns "
            "the same entries and raises the same error."
        ),
        edits=[
            Edit(
                file="school/timetable.py",
                old_code='"""Timetable of a school."""\n',
                new_code=(
                    '"""Timetable of a school."""\n\n'
                    "from dataclasses import dataclass\n\n\n"
                    "@dataclass(frozen=True)\n"
                    "class TimeSlot:\n"
                    "    weekday: str\n"
                    "    start: int\n"
                    "    end: int\n"
                ),
            ),
            Edit(
                file="school/timetable.py",
                old_code=(
                    "def schedule_class(course, teacher, room, weekday, start, "
                    "end):\n"
                    "    if end <= start:\n"
                    '        raise ValueError("A class must end after it starts.")\n'
                    '    time = f"{weekday} {start}-{end}"'
                ),
                new_code=(
                    "def schedule_class(course, teacher, room, slot):\n"
                    "    if slot.end <= slot.start:\n"
                    '        raise ValueError("A class must end after it starts.")\n'
                    '    time = f"{slot.weekday} {slot.start}-{slot.end}"'
                ),
            ),
            Edit(
                file="tests/test_timetable.py",
                old_code="from school.timetable import schedule_class",
                new_code="from school.timetable import TimeSlot, schedule_class",
            ),
            Edit(
                file="tests/test_timetable.py",
                old_code='schedule_class("Math", "Ana", "B12", "mon", 8, 10)',
                new_code='schedule_class("Math", "Ana", "B12", TimeSlot("mon", 8, 10))',
            ),
            Edit(
                file="tests/test_timetable.py",
                old_code='schedule_class("Math", "Ana", "B12", "mon", 10, 8)',
                new_code='schedule_class("Math", "Ana", "B12", TimeSlot("mon", 10, 8))',
            ),
        ],
        justification=(
            "Introduces the TimeSlot parameter object for the weekday, start and "
            "end of schedule_class, which now has 4 parameters."
        ),
    ),
)

PROMPT = SmellPrompt(
    smell_type="Long parameter list",
    detection=(
        "DPy reports a Long parameter list for each function or method with more "
        "than 5 parameters; self is not counted. The occurrence lines go from "
        "the definition to the end of the function."
    ),
    technique=(
        "Reduce the parameters and update every caller:\n"
        "- Introduce Parameter Object: group parameters that belong together "
        "(they describe one thing and are passed together) in a new frozen "
        "dataclass, defined at module level before the function, and replace "
        "them with one parameter.\n"
        "- Preserve Whole Object: if the callers take several arguments from one "
        "object, pass that object instead.\n"
        "Then use find_references to find every call, in this file, in the "
        "files that import it and in the tests, and update each one."
    ),
    rules=(
        "Update every call, including those in tests, passing the same values: "
        "tests may change only how they call the function.",
        "Do not hide parameters in *args or **kwargs, make them keyword-only or "
        "positional-only, or remove a parameter by fixing its value: the "
        "function must receive the same information.",
        "Keep the names and the order of the parameters that stay.",
    ),
    example=EXAMPLE,
)


class LongParameterAgent(SmellAgent):
    prompt = PROMPT
