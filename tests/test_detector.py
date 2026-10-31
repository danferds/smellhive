from collections import Counter
from pathlib import Path

import pytest

from py_smell_agents.detector import detect_smells, dpy_path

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
