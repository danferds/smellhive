"""LongIdentifierAgent: renomeia o identificador longo em todos os usos."""

from py_smell_agents.agents.prompts import Example, SmellPrompt
from py_smell_agents.agents.smell_agent import SmellAgent
from py_smell_agents.contracts import Edit, Occurrence, RefactoringOutput

STATS = '''\
"""Statistics of the readings of weather stations."""


def average_temperature_of_the_readings(readings):
    temperatures = [reading.temperature for reading in readings]
    return sum(temperatures) / max(len(temperatures), 1)


def warmest_station(stations):
    return max(stations, key=lambda s: average_temperature_of_the_readings(s.readings))
'''

TEST_STATS = """\
from types import SimpleNamespace

from weather.stats import average_temperature_of_the_readings, warmest_station


def reading(temperature):
    return SimpleNamespace(temperature=temperature)


def test_average_temperature_of_the_readings():
    readings = [reading(20.0), reading(30.0)]
    assert average_temperature_of_the_readings(readings) == 25.0
    assert average_temperature_of_the_readings([]) == 0.0


def test_warmest_station():
    north = SimpleNamespace(readings=[reading(18.0), reading(20.0)])
    south = SimpleNamespace(readings=[reading(27.0)])
    assert warmest_station([north, south]) is south
"""

EXAMPLE = Example(
    files={
        "weather/__init__.py": "",
        "weather/stats.py": STATS,
        "tests/__init__.py": "",
        "tests/test_stats.py": TEST_STATS,
    },
    occurrence=Occurrence(
        occurrence_id="Long identifier:average_temperature_of_the_readings:4",
        smell_type="Long identifier",
        file="weather/stats.py",
        module="stats",
        class_name="",
        function_name="average_temperature_of_the_readings",
        line_start=4,
        line_end=4,
        details=(
            "Identifier'average_temperature_of_the_readings' exceeds the maximum "
            "length of 30 characters."
        ),
    ),
    output=RefactoringOutput(
        plan=(
            "1. DPy reports the name of the function "
            "average_temperature_of_the_readings (35 characters), defined on "
            "line 4.\n"
            "2. Rename it to average_temperature (19 characters): it still says "
            "what the function computes, and the name is not used in the "
            "module.\n"
            "3. find_references shows its uses: the lambda in warmest_station "
            "(line 10) and, in tests/test_stats.py, the import and two calls. I "
            "will rename them all; the test function keeps its name.\n"
            "4. Only the name changes, so every caller gets the same results."
        ),
        edits=[
            Edit(
                file="weather/stats.py",
                old_code="def average_temperature_of_the_readings(readings):",
                new_code="def average_temperature(readings):",
            ),
            Edit(
                file="weather/stats.py",
                old_code=(
                    "key=lambda s: average_temperature_of_the_readings(s.readings)"
                ),
                new_code="key=lambda s: average_temperature(s.readings)",
            ),
            Edit(
                file="tests/test_stats.py",
                old_code=(
                    "from weather.stats import average_temperature_of_the_readings, "
                    "warmest_station"
                ),
                new_code=(
                    "from weather.stats import average_temperature, warmest_station"
                ),
            ),
            Edit(
                file="tests/test_stats.py",
                old_code=(
                    "    assert average_temperature_of_the_readings(readings) == "
                    "25.0\n"
                    "    assert average_temperature_of_the_readings([]) == 0.0"
                ),
                new_code=(
                    "    assert average_temperature(readings) == 25.0\n"
                    "    assert average_temperature([]) == 0.0"
                ),
            ),
        ],
        justification=(
            "Renames average_temperature_of_the_readings to average_temperature "
            "and updates its uses in the module and in the tests."
        ),
    ),
)

PROMPT = SmellPrompt(
    smell_type="Long identifier",
    detection=(
        "DPy reports a Long identifier for each name with more than 30 "
        "characters defined in the module: variables, functions, methods, "
        "classes and attributes. The identifier is in the DPy details."
    ),
    technique=(
        "Apply Rename: give the identifier a name with at most 30 characters "
        "that still says what it holds or does (total_before_discounts, not "
        "tbd):\n"
        "1. Follow the style of the code (snake_case for variables and "
        "functions, CapWords for classes, UPPER_CASE for constants) and choose a "
        "name that is not used in the same scope.\n"
        "2. Find every use: in the function, for a local variable; with "
        "find_references, for a function, method, class, attribute or module "
        "variable, including the files that import it and the tests.\n"
        "3. Rename the definition and every use."
    ),
    rules=(
        "Rename only the reported identifier. Do not rename test functions, even "
        "if their names contain the identifier.",
        "Do not keep the old name as an alias (old = new): DPy would still report it.",
    ),
    example=EXAMPLE,
)


class LongIdentifierAgent(SmellAgent):
    prompt = PROMPT
