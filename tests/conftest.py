import shutil
import subprocess
from pathlib import Path

import pytest

from py_smell_agents.workspace_manager import WorkspaceManager

FIXTURES = Path(__file__).parent / "fixtures"


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def git_commit(repo, message):
    git(repo, "add", ".")
    identity = ["-c", "user.name=t", "-c", "user.email=t@t"]
    git(repo, *identity, "commit", "-q", "-m", message)


@pytest.fixture
def smelly_copy(tmp_path):
    """Cópia do projeto de exemplo, sem git."""
    return Path(
        shutil.copytree(
            FIXTURES / "smelly_project",
            tmp_path / "repo",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    )


@pytest.fixture
def smelly_repo(smelly_copy):
    """Cópia do projeto de exemplo como repositório git com um commit."""
    git(smelly_copy, "init", "-q")
    git_commit(smelly_copy, "inicial")
    return smelly_copy


@pytest.fixture
def workspace(smelly_repo):
    with WorkspaceManager.create(smelly_repo, "orders/service.py") as ws:
        yield ws
