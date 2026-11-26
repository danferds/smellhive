import subprocess
import sys
from pathlib import Path

from smellhive.api import environment
from smellhive.api.environment import check_python, find_python

BIN = "Scripts/python.exe" if sys.platform == "win32" else "bin/python"


def fake_venv(repo, name):
    python = repo / name / BIN
    python.parent.mkdir(parents=True)
    python.write_text("")
    return python


def test_interpreter_with_pytest_is_accepted():
    assert check_python(Path(sys.executable)) is None


def test_interpreter_that_does_not_run_is_reported(tmp_path):
    assert check_python(tmp_path / "python.exe") == "does not run; recreate it."


def test_environment_without_pytest_is_not_used(tmp_path):
    venv = str(tmp_path / ".venv")
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", venv], check=True)
    env = find_python(tmp_path)
    assert env.python is None
    assert env.message.startswith(
        "The .venv environment does not have pytest; install it with:"
    )


def test_dot_venv_comes_first(tmp_path, monkeypatch):
    monkeypatch.setattr(environment, "check_python", lambda python: None)
    fake_venv(tmp_path, "venv")
    python = fake_venv(tmp_path, ".venv")
    env = find_python(tmp_path)
    assert (env.python, env.message) == (
        python.as_posix(),
        "Using the .venv environment.",
    )


def test_repository_without_environment(tmp_path):
    env = find_python(tmp_path)
    assert env.python is None
    assert env.message.startswith("No virtual environment (.venv, venv, env)")
