"""EmptyCatchAgent: torna explícito o tratamento do erro ignorado no except."""

from py_smell_agents.agents.prompts import Example, SmellPrompt
from py_smell_agents.agents.smell_agent import SmellAgent
from py_smell_agents.contracts import Edit, Occurrence, RefactoringOutput

SETTINGS = '''\
"""Settings of the weather station app."""

import json
from pathlib import Path

DEFAULTS = {"units": "metric", "city": "Recife"}


def load_settings(path: Path) -> dict:
    settings = dict(DEFAULTS)
    try:
        settings.update(json.loads(path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        pass
    return settings
'''

TEST_SETTINGS = """\
import json

from weather.settings import load_settings


def test_defaults_without_a_settings_file(tmp_path):
    expected = {"units": "metric", "city": "Recife"}
    assert load_settings(tmp_path / "settings.json") == expected


def test_settings_file_overrides_the_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"units": "imperial"}), encoding="utf-8")
    assert load_settings(path) == {"units": "imperial", "city": "Recife"}
"""

EXAMPLE = Example(
    files={
        "weather/__init__.py": "",
        "weather/settings.py": SETTINGS,
        "tests/__init__.py": "",
        "tests/test_settings.py": TEST_SETTINGS,
    },
    occurrence=Occurrence(
        occurrence_id="Empty catch block:load_settings:13",
        smell_type="Empty catch block",
        file="weather/settings.py",
        module="settings",
        class_name="",
        function_name="load_settings",
        line_start=13,
        line_end=13,
        details="Empty catch block found in load_settings.",
    ),
    output=RefactoringOutput(
        plan=(
            "1. DPy reports the except FileNotFoundError clause on line 13 of "
            "load_settings: its body is only pass, so a missing settings file "
            "is silently ignored.\n"
            "2. A missing file means that the defaults are used, which is worth "
            "recording. I will add a module logger after the imports and replace "
            "pass with a logger.info call that names the file. The except clause "
            "catches the same exception.\n"
            "3. No other code changes.\n"
            "4. load_settings returns the same settings and raises the same "
            "exceptions; it only logs a message."
        ),
        edits=[
            Edit(
                file="weather/settings.py",
                old_code="import json\nfrom pathlib import Path\n",
                new_code=(
                    "import json\nimport logging\nfrom pathlib import Path\n\n"
                    "logger = logging.getLogger(__name__)\n"
                ),
            ),
            Edit(
                file="weather/settings.py",
                old_code="    except FileNotFoundError:\n        pass",
                new_code=(
                    "    except FileNotFoundError:\n"
                    '        logger.info("No settings file at %s; using the '
                    'defaults.", path)'
                ),
            ),
        ],
        justification=(
            "Logs the missing settings file in load_settings instead of ignoring "
            "it silently; the defaults are still used."
        ),
    ),
)

PROMPT = SmellPrompt(
    smell_type="Empty catch block",
    detection=(
        "DPy reports an Empty catch block for each except clause, inside a "
        "function or method, whose body has only pass statements or a single "
        "return statement, with or without a value. The occurrence line is the "
        "line of the except clause."
    ),
    technique=(
        "Make the handling of the error explicit, keeping the program's results:\n"
        "1. Work out why the error is ignored: an expected case with a fallback "
        "(a missing file, an invalid input) or a failure that someone should "
        "know about.\n"
        "2. If someone should know about it, log it: create a module logger "
        "after the imports if there is none (logger = "
        "logging.getLogger(__name__)) and replace pass with a logger call, at a "
        "suitable level, that says what failed and what happens next. A return "
        "in the except clause stays after the logger call.\n"
        "3. If ignoring the error is the intended behavior and a log would be "
        "noise, state that intent with contextlib.suppress(<the same "
        "exceptions>) around the code of the try block, in place of the "
        "try/except."
    ),
    rules=(
        "Handle the same exceptions as before: do not catch more or fewer errors.",
        "Do not replace pass with another statement that silently ignores the "
        "error, such as ..., continue, break or a dummy assignment.",
    ),
    example=EXAMPLE,
)


class EmptyCatchAgent(SmellAgent):
    prompt = PROMPT
