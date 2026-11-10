"""Plugin do pytest que o subcomando dataset carrega no ambiente do projeto, onde
o py_smell_agents não está instalado: só usa o pytest e o coverage.
"""

import json
import os

import coverage

_tests = {}


def _switch(context):
    cov = coverage.Coverage.current()
    if cov is not None:
        cov.switch_context(context)


def pytest_itemcollected(item):
    path = getattr(item, "path", None) or item.fspath
    _tests[item.nodeid] = {"file": str(path), "ran": False, "failed": False}


def pytest_runtest_logstart(nodeid, location):
    _switch(nodeid)


def pytest_runtest_logfinish(nodeid, location):
    _switch("")


def pytest_runtest_logreport(report):
    test = _tests.get(report.nodeid)
    if test is None:
        return
    if report.when == "call":
        test["ran"] = True
    if report.outcome != "passed":
        test["failed"] = True


def pytest_sessionfinish(session):
    results = {
        nodeid: {"file": t["file"], "passed": t["ran"] and not t["failed"]}
        for nodeid, t in _tests.items()
    }
    with open(os.environ["PY_SMELL_TEST_RESULTS"], "w", encoding="utf-8") as f:
        json.dump(results, f)
