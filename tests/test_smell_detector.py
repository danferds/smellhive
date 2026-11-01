import json
from collections import Counter
from pathlib import Path

import pytest

from py_smell_agents.analysis.smell_detector import (
    detect_occurrences,
    detect_smells,
    dpy_path,
    run_smell_detector,
)
from py_smell_agents.contracts import SMELL_TYPES, SmellReport

FIXTURE = Path(__file__).parent / "fixtures" / "smelly.py"

pytestmark = pytest.mark.skipif(
    not dpy_path().exists(), reason="DPy não instalado (scripts/install_dpy.py)"
)


def test_detects_implementation_smells_in_file():
    smells = detect_smells(FIXTURE)
    kinds = Counter(s.smell for s in smells)

    assert kinds["Complex conditional"] == 1
    assert kinds["Empty catch block"] == 1
    assert kinds["Long identifier"] == 1
    assert kinds["Long Lambda Function"] == 1
    assert kinds["Long message chain"] == 1
    assert kinds["Long parameter list"] == 1
    assert kinds["Long statement"] == 1
    assert kinds["Magic number"] > 0
    assert all(s.file == str(FIXTURE.resolve()) for s in smells)
    assert all(s.line_start and s.line_end for s in smells)

    long_params = next(s for s in smells if s.smell == "Long parameter list")
    assert (long_params.line_start, long_params.line_end) == (4, 13)


def test_detects_in_directory():
    smells = detect_smells(FIXTURE.parent)
    assert any(s.smell == "Long parameter list" for s in smells)


SMELLY_PROJECT = Path(__file__).parent / "fixtures" / "smelly_project"
SERVICE = "orders/service.py"


def test_sample_project_has_every_implementation_smell():
    occurrences = detect_occurrences(SMELLY_PROJECT, SERVICE)
    kinds = Counter(o.smell_type for o in occurrences)
    assert kinds == {smell: 1 for smell in SMELL_TYPES} | {"Magic number": 2}
    assert {o.occurrence_id for o in occurrences} == {
        "Long parameter list:create_invoice:13",
        "Long identifier:items_subtotal:22",
        "Magic number:shipping_cost:32:2.5",
        "Magic number:shipping_cost:32:10",
        "Empty catch block:parse_quantity:38",
        "Missing default:status_label:43",
        "Complex conditional:has_free_shipping:55",
        "Long Lambda Function:sort_items:61",
        "Long message chain:customer_region:66",
        "Long statement:format_summary:71",
        "Complex method:discount_rate:74",
        "Long method:build_report:93",
    }
    assert all(o.file == SERVICE for o in occurrences)
    lines = [o.line_start for o in occurrences]
    assert lines == sorted(lines)


def test_occurrence_ids_are_unique_when_dpy_repeats_a_smell():
    occurrences = detect_occurrences(FIXTURE.parent, FIXTURE.name)
    ids = [o.occurrence_id for o in occurrences]
    assert len(ids) == len(set(ids))
    assert "Magic number:process:13:2" in ids
    assert "Magic number:process:13:2#2" in ids


def test_run_smell_detector_writes_report(tmp_path):
    out = tmp_path / "run" / "smells_detected_run-1.json"
    run_id = "repo/orders.service/run-1"
    report = run_smell_detector(SMELLY_PROJECT, SERVICE, out, run_id)
    saved = json.loads(out.read_text("utf-8"))
    assert saved["run_id"] == run_id
    assert SmellReport.model_validate(saved) == report
    assert saved["target_file"] == SERVICE
    assert saved["counts"]["Magic number"] == 2
    assert len(saved["occurrences"]) == 12
    first = saved["occurrences"][0]
    assert first == {
        "occurrence_id": "Long parameter list:create_invoice:13",
        "smell_type": "Long parameter list",
        "file": SERVICE,
        "module": "service",
        "class_name": "",
        "function_name": "create_invoice",
        "line_start": 13,
        "line_end": 19,
        "details": "create_invoice has 6 parameters, exceeding the max of 5.",
    }
