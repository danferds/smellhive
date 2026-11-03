"""LongStatementAgent: divide o comando longo com variáveis explicativas."""

from py_smell_agents.agents.prompts import Example, SmellPrompt
from py_smell_agents.agents.smell_agent import SmellAgent
from py_smell_agents.contracts import Edit, Occurrence, RefactoringOutput

ALERTS = '''\
"""Alerts sent to the owners of weather stations."""


def render_alert(station_name, temperature, humidity):
    return f"{station_name}: {temperature:.1f} C, {humidity}% humidity"


def notify(station, reading, sender):
    sender.send(station.owner_email, f"Alert for {station.name}", render_alert(station.name, reading.temperature, reading.humidity))
'''

TEST_ALERTS = """\
from types import SimpleNamespace

from weather.alerts import notify


class FakeSender:
    def __init__(self):
        self.sent = []

    def send(self, to, subject, body):
        self.sent.append((to, subject, body))


def test_notify_sends_the_alert_to_the_owner():
    station = SimpleNamespace(name="Recife", owner_email="ana@example.com")
    reading = SimpleNamespace(temperature=31.26, humidity=80)
    sender = FakeSender()
    notify(station, reading, sender)
    assert sender.sent == [
        ("ana@example.com", "Alert for Recife", "Recife: 31.3 C, 80% humidity")
    ]
"""

EXAMPLE = Example(
    files={
        "weather/__init__.py": "",
        "weather/alerts.py": ALERTS,
        "tests/__init__.py": "",
        "tests/test_alerts.py": TEST_ALERTS,
    },
    occurrence=Occurrence(
        occurrence_id="Long statement:notify:9",
        smell_type="Long statement",
        file="weather/alerts.py",
        module="alerts",
        class_name="",
        function_name="notify",
        line_start=9,
        line_end=9,
        details=(
            "A statement with 128 chars in notify exceeds the maximum length of "
            "100 characters."
        ),
    ),
    output=RefactoringOutput(
        plan=(
            "1. DPy reports the statement on line 9 of notify (128 characters): "
            "a call to sender.send with three long arguments.\n"
            "2. Extract Variable: assign the subject and the body of the message "
            "to the variables subject and body before the call, and pass them to "
            "sender.send. Each statement stays under 100 characters.\n"
            "3. No other code changes.\n"
            "4. Building the subject and the body before the call only moves "
            "the read of station.owner_email after them, and attribute reads "
            "have no side effects, so the same message is sent."
        ),
        edits=[
            Edit(
                file="weather/alerts.py",
                old_code=(
                    '    sender.send(station.owner_email, f"Alert for '
                    '{station.name}", render_alert(station.name, '
                    "reading.temperature, reading.humidity))"
                ),
                new_code=(
                    '    subject = f"Alert for {station.name}"\n'
                    "    body = render_alert(station.name, reading.temperature, "
                    "reading.humidity)\n"
                    "    sender.send(station.owner_email, subject, body)"
                ),
            ),
        ],
        justification=(
            "Splits the long call in notify by extracting the subject and the "
            "body of the alert into variables."
        ),
    ),
)

PROMPT = SmellPrompt(
    smell_type="Long statement",
    detection=(
        "DPy reports a Long statement for each statement with more than 100 "
        "characters, in functions, methods and at module level. It measures "
        "the statement's code with normalized spacing, so splitting it over "
        "several lines does not change the count."
    ),
    technique=(
        "Apply Extract Variable to split the statement into shorter ones:\n"
        "1. Find the parts of the statement that can be named: long arguments, "
        "sub-expressions, parts of a string.\n"
        "2. Assign each part to a local variable whose name says what it holds, "
        "in statements before the original one.\n"
        "3. Use the variables in the original statement, so that every "
        "statement has at most 100 characters."
    ),
    rules=(
        "Keep the order and the number of the calls with side effects. A part "
        "that runs only under a condition (after and, or, or in a conditional "
        "expression) must stay under that condition: leave it in place or move "
        "it to a function.",
        "Do not just reformat the statement (line breaks, spaces) or shorten "
        "names: split it into shorter statements.",
    ),
    example=EXAMPLE,
)


class LongStatementAgent(SmellAgent):
    prompt = PROMPT
