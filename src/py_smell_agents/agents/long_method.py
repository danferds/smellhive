"""LongMethodAgent: divide o método longo com Extract Method."""

from py_smell_agents.agents.prompts import Example, SmellPrompt
from py_smell_agents.agents.smell_agent import SmellAgent
from py_smell_agents.contracts import Edit, Occurrence, RefactoringOutput

DAILY = '''\
"""Daily summary of the readings of a weather station."""

DIGITS = 1
STORM_WIND = 60.0


def daily_summary(readings):
    summary = {"readings": len(readings)}

    temperatures = [r.temperature for r in readings]
    summary["min_temperature"] = min(temperatures, default=None)
    summary["max_temperature"] = max(temperatures, default=None)
    if temperatures:
        mean = sum(temperatures) / len(temperatures)
        summary["mean_temperature"] = round(mean, DIGITS)
    else:
        summary["mean_temperature"] = None

    humidities = [r.humidity for r in readings]
    summary["min_humidity"] = min(humidities, default=None)
    summary["max_humidity"] = max(humidities, default=None)
    if humidities:
        mean = sum(humidities) / len(humidities)
        summary["mean_humidity"] = round(mean, DIGITS)
    else:
        summary["mean_humidity"] = None

    pressures = [r.pressure for r in readings]
    summary["min_pressure"] = min(pressures, default=None)
    summary["max_pressure"] = max(pressures, default=None)
    summary["pressure_drop"] = pressures[0] - pressures[-1] if pressures else None

    winds = [r.wind_speed for r in readings]
    summary["max_wind"] = max(winds, default=None)
    summary["storm_readings"] = sum(1 for speed in winds if speed >= STORM_WIND)

    gusts = [r.gust for r in readings if r.gust is not None]
    summary["max_gust"] = max(gusts, default=None)
    summary["gust_readings"] = len(gusts)

    rain = [r.rain for r in readings if r.rain is not None]
    summary["rain_total"] = round(sum(rain), DIGITS)
    summary["rainy_readings"] = sum(1 for amount in rain if amount > 0)
    summary["dry"] = summary["rainy_readings"] == 0

    counts = {}
    for r in readings:
        counts[r.station] = counts.get(r.station, 0) + 1
    summary["readings_by_station"] = counts
    summary["stations"] = sorted(counts)

    hours = sorted({r.hour for r in readings})
    summary["first_hour"] = hours[0] if hours else None
    summary["last_hour"] = hours[-1] if hours else None
    summary["hours_covered"] = len(hours)
    return summary
'''

TEST_DAILY = """\
from types import SimpleNamespace

from weather.daily import daily_summary


def reading(station, hour, temperature, rain=None):
    return SimpleNamespace(
        station=station,
        hour=hour,
        temperature=temperature,
        humidity=70,
        pressure=1012.0,
        wind_speed=12.0,
        gust=None,
        rain=rain,
    )


def test_daily_summary():
    summary = daily_summary([reading("A", 9, 20.0, 0.0), reading("B", 15, 25.0, 2.5)])
    assert summary["mean_temperature"] == 22.5
    assert summary["rain_total"] == 2.5
    assert summary["rainy_readings"] == 1
    assert summary["dry"] is False
    assert summary["readings_by_station"] == {"A": 1, "B": 1}


def test_empty_day():
    summary = daily_summary([])
    assert summary["readings"] == 0
    assert summary["rain_total"] == 0
    assert summary["dry"] is True
"""

EXAMPLE = Example(
    files={
        "weather/__init__.py": "",
        "weather/daily.py": DAILY,
        "tests/__init__.py": "",
        "tests/test_daily.py": TEST_DAILY,
    },
    occurrence=Occurrence(
        occurrence_id="Long method:daily_summary:7",
        smell_type="Long method",
        file="weather/daily.py",
        module="daily",
        class_name="",
        function_name="daily_summary",
        line_start=7,
        line_end=56,
        details="Method 'daily_summary' is too long (42 lines).",
    ),
    output=RefactoringOutput(
        plan=(
            "1. DPy reports daily_summary (lines 7-56): 42 lines, not counting "
            "the blank ones.\n"
            "2. Extract Method: the function is a sequence of independent "
            "sections. The rain section (lines 41-44) computes three keys from "
            "the readings; I will move it to the new function "
            "_rain_summary(readings), defined before daily_summary, which returns "
            "them in a dict, and call summary.update(_rain_summary(readings)) in "
            "its place. daily_summary drops to 39 lines.\n"
            "3. No other code changes.\n"
            "4. update adds the same keys, with the same values and in the same "
            "order, at the same point, so daily_summary returns the same summary."
        ),
        edits=[
            Edit(
                file="weather/daily.py",
                old_code="def daily_summary(readings):\n",
                new_code=(
                    "def _rain_summary(readings):\n"
                    "    rain = [r.rain for r in readings if r.rain is not None]\n"
                    "    total = round(sum(rain), DIGITS)\n"
                    "    rainy = sum(1 for amount in rain if amount > 0)\n"
                    '    return {"rain_total": total, "rainy_readings": rainy, '
                    '"dry": rainy == 0}\n\n\n'
                    "def daily_summary(readings):\n"
                ),
            ),
            Edit(
                file="weather/daily.py",
                old_code=(
                    "    rain = [r.rain for r in readings if r.rain is not None]\n"
                    '    summary["rain_total"] = round(sum(rain), DIGITS)\n'
                    '    summary["rainy_readings"] = sum(1 for amount in rain if '
                    "amount > 0)\n"
                    '    summary["dry"] = summary["rainy_readings"] == 0\n'
                ),
                new_code="    summary.update(_rain_summary(readings))\n",
            ),
        ],
        justification=(
            "Extracts the rain section of daily_summary into _rain_summary, "
            "bringing daily_summary down to 39 lines."
        ),
    ),
)

PROMPT = SmellPrompt(
    smell_type="Long method",
    detection=(
        "DPy reports a Long method for each function or method with more than "
        "40 lines, from the def line to the end, not counting blank lines and "
        "comments; nested functions count toward the enclosing function. The "
        "occurrence lines go from the definition to the end of the function."
    ),
    technique=(
        "Apply Extract Method until the method has at most 40 lines:\n"
        "1. Split the method into cohesive blocks: sections that compute one "
        "thing, often separated by blank lines or comments.\n"
        "2. Move one or more blocks to new functions at module level (or "
        "methods, in a class), defined before the method, with names that say "
        "what they compute. Pass the values each block reads as parameters and "
        "return the values it produces.\n"
        "3. Replace each block with a call, keeping the order of the statements."
    ),
    rules=(
        "Do not define the new functions inside the method: their lines count "
        "toward it.",
        "Do not join statements or lines to shorten the method: move code to new "
        "functions.",
        "Each new function must have at most 40 lines, 5 parameters and complexity 6.",
    ),
    example=EXAMPLE,
)


class LongMethodAgent(SmellAgent):
    prompt = PROMPT
