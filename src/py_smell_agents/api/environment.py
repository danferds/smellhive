"""Ambiente virtual do projeto alvo, para rodar os testes dele."""

import subprocess
import sys
from pathlib import Path

from py_smell_agents.api.models import PythonEnv
from py_smell_agents.transformation.targeted_test_runner import project_env

VENVS = (".venv", "venv", "env")
CHECK_TIMEOUT = 60


def find_python(repo: Path) -> PythonEnv:
    for name in VENVS:
        python = _interpreter(repo / name)
        if python is None:
            continue
        problem = check_python(python)
        if problem:
            return PythonEnv(message=f"O ambiente {name} {problem}")
        return PythonEnv(python=python.as_posix(), message=f"Usando o ambiente {name}.")
    names = ", ".join(VENVS)
    return PythonEnv(
        message=f"Nenhum ambiente virtual ({names}) na raiz do projeto; "
        "os testes vão rodar sem as dependências dele."
    )


def check_python(python: Path) -> str | None:
    """Por que esse Python não serve para rodar os testes; None se serve."""
    try:
        proc = subprocess.run(
            [str(python), "-c", "import pytest"],
            capture_output=True,
            timeout=CHECK_TIMEOUT,
            env=project_env(),
        )
    except (OSError, subprocess.TimeoutExpired):
        return "não executa; recrie-o."
    if proc.returncode:
        return f"não tem o pytest; instale com: {python} -m pip install pytest"
    return None


def _interpreter(venv: Path) -> Path | None:
    python = venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    return python if python.is_file() else None
