"""MissingDefaultAgent: acrescenta ao match o caso padrão (case _)."""

from py_smell_agents.agents.prompts import Example, SmellPrompt
from py_smell_agents.agents.smell_agent import SmellAgent
from py_smell_agents.contracts import Edit, Occurrence, RefactoringOutput

ICONS = '''\
"""Icons shown next to each forecast."""


def forecast_icon(condition: str) -> str | None:
    match condition:
        case "sunny":
            return "sun"
        case "cloudy":
            return "cloud"
        case "rain" | "storm":
            return "umbrella"
'''

TEST_ICONS = """\
from weather.icons import forecast_icon


def test_known_conditions():
    assert forecast_icon("sunny") == "sun"
    assert forecast_icon("storm") == "umbrella"


def test_unknown_condition_has_no_icon():
    assert forecast_icon("fog") is None
"""

EXAMPLE = Example(
    files={
        "weather/__init__.py": "",
        "weather/icons.py": ICONS,
        "tests/__init__.py": "",
        "tests/test_icons.py": TEST_ICONS,
    },
    occurrence=Occurrence(
        occurrence_id="Missing default:forecast_icon:4",
        smell_type="Missing default",
        file="weather/icons.py",
        module="icons",
        class_name="",
        function_name="forecast_icon",
        line_start=4,
        line_end=4,
        details="Missing default case in forecast_icon.",
    ),
    output=RefactoringOutput(
        plan=(
            "1. DPy reports forecast_icon (line 4): its match statement, on line "
            "5, has no default case.\n"
            "2. When no case matches, the match ends and so does the function, "
            "which returns None. I will add case _: return None as the last "
            "case.\n"
            "3. No other code changes.\n"
            "4. Unknown conditions still return None and the other cases are "
            "unchanged, so the behavior is the same."
        ),
        edits=[
            Edit(
                file="weather/icons.py",
                old_code=(
                    '        case "rain" | "storm":\n            return "umbrella"'
                ),
                new_code=(
                    '        case "rain" | "storm":\n            return "umbrella"\n'
                    "        case _:\n            return None"
                ),
            ),
        ],
        justification=(
            "Adds a default case to the match in forecast_icon, making explicit "
            "that unknown conditions have no icon (None)."
        ),
    ),
)

PROMPT = SmellPrompt(
    smell_type="Missing default",
    detection=(
        "DPy reports a Missing default for each function or method with a match "
        "statement that has no default case (case _:). The occurrence line is "
        "the line where the function starts."
    ),
    technique=(
        "Add a default case that makes explicit what already happens to the "
        "other values:\n"
        "1. Find the match statement without a case _: in the function.\n"
        "2. Work out what happens today when no case matches: the code after "
        "the match runs, or the function ends and returns None.\n"
        "3. Add case _: as the last case, with a body that does exactly that: "
        "return None if the function would end there and return None, pass if "
        "the code after the match must run."
    ),
    rules=(
        "The default case is case _: with no guard (if ...), as the last case of "
        "the match.",
        "Do not change the other cases or raise an error in the default case: "
        "the values that match no case must behave as before.",
    ),
    example=EXAMPLE,
)


class MissingDefaultAgent(SmellAgent):
    prompt = PROMPT
