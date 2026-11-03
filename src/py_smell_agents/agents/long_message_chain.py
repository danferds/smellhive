"""LongMessageChainAgent: encurta a cadeia de acessos (Hide Delegate)."""

from py_smell_agents.agents.prompts import Example, SmellPrompt
from py_smell_agents.agents.smell_agent import SmellAgent
from py_smell_agents.contracts import Edit, Occurrence, RefactoringOutput

STATIONS = '''\
"""Weather stations and where they are."""

from dataclasses import dataclass


@dataclass
class Country:
    name: str


@dataclass
class City:
    name: str
    country: Country


@dataclass
class Station:
    code: str
    city: City


def station_label(station: Station) -> str:
    country = station.city.country.name
    return f"{station.code} ({country})"
'''

TEST_STATIONS = """\
from weather.stations import City, Country, Station, station_label


def test_station_label():
    station = Station("REC01", City("Recife", Country("Brazil")))
    assert station_label(station) == "REC01 (Brazil)"
"""

EXAMPLE = Example(
    files={
        "weather/__init__.py": "",
        "weather/stations.py": STATIONS,
        "tests/__init__.py": "",
        "tests/test_stations.py": TEST_STATIONS,
    },
    occurrence=Occurrence(
        occurrence_id="Long message chain:station_label:24",
        smell_type="Long message chain",
        file="weather/stations.py",
        module="stations",
        class_name="",
        function_name="station_label",
        line_start=24,
        line_end=24,
        details=(
            "A long chain of attributes has 4 chains, more than the recommended "
            "4 chains."
        ),
    ),
    output=RefactoringOutput(
        plan=(
            "1. DPy reports the chain station.city.country.name on line 24 of "
            "station_label: 4 names.\n"
            "2. Hide Delegate: Station is a class of the project, so I will add "
            "a country_name property to it that returns self.city.country.name "
            "(3 names, self is not counted) and read station.country_name in "
            "station_label.\n"
            "3. No other code changes: Station keeps its fields.\n"
            "4. The property returns the same value as the chain, so "
            "station_label returns the same label."
        ),
        edits=[
            Edit(
                file="weather/stations.py",
                old_code=("class Station:\n    code: str\n    city: City\n"),
                new_code=(
                    "class Station:\n    code: str\n    city: City\n\n"
                    "    @property\n"
                    "    def country_name(self) -> str:\n"
                    "        return self.city.country.name\n"
                ),
            ),
            Edit(
                file="weather/stations.py",
                old_code="    country = station.city.country.name",
                new_code="    country = station.country_name",
            ),
        ],
        justification=(
            "Adds the country_name property to Station, so station_label no "
            "longer navigates through the city and the country."
        ),
    ),
)

PROMPT = SmellPrompt(
    smell_type="Long message chain",
    detection=(
        "DPy reports a Long message chain for each chain of attribute accesses "
        "and method calls with 4 or more names, inside a function or method: "
        "station.city.country.name has 4 names and a.b().c has 3. self is not "
        "counted."
    ),
    technique=(
        "Shorten the chain, so that the code does not navigate through so many "
        "objects:\n"
        "- Hide Delegate, when the classes of the chain are in the project: add "
        "a method or property to a class of the chain that returns what the "
        "caller needs, and use it (station.country_name instead of "
        "station.city.country.name).\n"
        "- Extract Variable, when they are not: keep an intermediate object of "
        "the chain in a variable with a meaningful name and continue from it "
        "(country = station.city.country, then country.name)."
    ),
    rules=(
        "Every chain you write, also in new methods and properties, must have at "
        "most 3 names (self is not counted).",
        "Do not just move the chain, unchanged, to another statement or function.",
    ),
    example=EXAMPLE,
)


class LongMessageChainAgent(SmellAgent):
    prompt = PROMPT
