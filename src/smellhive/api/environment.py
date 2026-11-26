"""Virtual environment of the target project, to run its tests."""

import subprocess
import sys
from pathlib import Path

from smellhive.api.models import PythonEnv
from smellhive.transformation.targeted_test_runner import project_env

VENVS = (".venv", "venv", "env")
CHECK_TIMEOUT = 60


def find_python(repo: Path) -> PythonEnv:
    for name in VENVS:
        python = _interpreter(repo / name)
        if python is None:
            continue
        problem = check_python(python)
        if problem:
            return PythonEnv(message=f"The {name} environment {problem}")
        return PythonEnv(
            python=python.as_posix(), message=f"Using the {name} environment."
        )
    names = ", ".join(VENVS)
    return PythonEnv(
        message=f"No virtual environment ({names}) at the project root; "
        "the tests will run without its dependencies."
    )


def check_python(python: Path) -> str | None:
    """Why this Python cannot run the tests; None if it can."""
    try:
        proc = subprocess.run(
            [str(python), "-c", "import pytest"],
            capture_output=True,
            timeout=CHECK_TIMEOUT,
            env=project_env(),
        )
    except (OSError, subprocess.TimeoutExpired):
        return "does not run; recreate it."
    if proc.returncode:
        return f"does not have pytest; install it with: {python} -m pip install pytest"
    return None


def _interpreter(venv: Path) -> Path | None:
    python = venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    return python if python.is_file() else None
