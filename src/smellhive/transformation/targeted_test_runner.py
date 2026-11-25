"""Runs pytest to check whether the refactoring of a smell occurrence broke the
tests of the modified files.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from smellhive.analysis.smell_detector import PROJECT_ROOT
from smellhive.project_index import find_related_tests, resolve_path
from smellhive.workspace_manager import WorkspaceManager

OUTPUT_TAIL_CHARS = 4000
SECRET_PREFIXES = ("LLM_", "OPENAI_", "LANGSMITH_", "LANGCHAIN_")
UNSTABLE_TESTS = PROJECT_ROOT / "config" / "testes_instaveis.json"


@dataclass(frozen=True)
class TestRun:
    test_files: list[str]
    exit_code: int
    outcomes: dict[str, str] = field(default_factory=dict)
    output: str = ""

    @property
    def passed(self) -> bool:
        return self.exit_code == 0


def run_tests(
    project_root: str | Path,
    test_files: list[str | Path],
    python: str = sys.executable,
    timeout: int = 600,
) -> TestRun:
    """Run pytest on the test files, with the target project's interpreter."""
    root = Path(project_root).resolve()
    files = [str(resolve_path(root, f)) for f in test_files]
    if not files:
        return TestRun(test_files=[], exit_code=5, output="No related tests.")

    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "report.xml"
        cmd = [
            python,
            "-m",
            "pytest",
            *files,
            "-q",
            "--continue-on-collection-errors",
            "--maxfail=0",
            "-p",
            "no:cacheprovider",
            f"--junitxml={report}",
            "-o",
            "junit_family=xunit2",
            *(f"--deselect={test}" for test in unstable_tests(root)),
        ]
        try:
            proc = subprocess.run(
                cmd,
                cwd=root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                env=project_env(root, python),
            )
        except subprocess.TimeoutExpired:
            return TestRun(
                test_files=files,
                exit_code=-1,
                output=f"pytest exceeded the time limit of {timeout}s.",
            )
        outcomes = _parse_junit(report) if report.exists() else {}

    output = (proc.stdout + proc.stderr)[-OUTPUT_TAIL_CHARS:]
    return TestRun(files, proc.returncode, outcomes, output)


class TestBaseline:
    """Result of the tests before the refactoring of an occurrence.

    It starts with the tests related to the target file. If the refactoring
    changes other files, the missing tests run on the code without the changes
    before the comparison.
    """

    __test__ = False

    def __init__(
        self,
        workspace: WorkspaceManager,
        python: str = sys.executable,
        files: list[str | Path] = (),
        outcomes: dict[str, str] | None = None,
    ):
        self.workspace = workspace
        self.python = python
        self.files: set[Path] = {Path(f) for f in files}
        self.outcomes: dict[str, str] = dict(outcomes or {})

    @classmethod
    def for_target(
        cls, workspace: WorkspaceManager, target_file: str, python: str = sys.executable
    ) -> "TestBaseline":
        baseline = cls(workspace, python)
        baseline.ensure(find_related_tests(workspace.path, [target_file]))
        return baseline

    def ensure(self, test_files: list[Path]) -> None:
        missing = sorted(set(test_files) - self.files)
        if not missing:
            return
        with self.workspace.pristine():
            root = self.workspace.path
            existing = [f for f in missing if resolve_path(root, f).is_file()]
            run = run_tests(root, existing, self.python)
        self.outcomes.update(run.outcomes)
        self.files.update(missing)


def broken_tests(before: TestRun | TestBaseline, after: TestRun) -> list[str]:
    """Tests that passed before the refactoring and do not pass after it (they
    failed, had an error or are no longer collected)."""
    return sorted(
        test
        for test, outcome in before.outcomes.items()
        if outcome == "passed" and after.outcomes.get(test) != "passed"
    )


def uncollected(run: TestRun) -> list[str]:
    """Test modules that pytest could not import (collection error)."""
    return sorted(
        test.split("::", 1)[1]
        for test, outcome in run.outcomes.items()
        if test.startswith("::") and outcome == "error"
    )


def baseline_problem(target_file: str, run: TestRun) -> str | None:
    """Why the related tests would not validate the refactoring of the file; None if
    at least one of them passes before it."""
    if not run.test_files:
        return (
            f"No tests related to {target_file}; there would be no way to validate "
            "the refactoring."
        )
    outcomes = list(run.outcomes.values())
    if "passed" in outcomes:
        return None
    if not outcomes or uncollected(run):
        cause = _first_error(run.output)
        return (
            "The related tests do not run before the refactoring"
            + (f" ({cause})" if cause else "")
            + ". Set up the project's virtual environment, with its dependencies "
            "and pytest."
        )
    return (
        f"None of the {len(outcomes)} related tests passes before the "
        "refactoring; there is no way to know whether it breaks anything."
    )


def _first_error(output: str) -> str | None:
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    for line in lines:
        if found := re.match(r"E\s+(\w+(?:Error|Exception)\b.*)", line):
            return found.group(1)
    return lines[-1] if lines else None


def unstable_tests(root: Path) -> list[str]:
    """Tests of the project that pass or fail by chance and are left out of all the
    test runs (config/testes_instaveis.json, by repository name)."""
    original = _original_repo(root)
    if original is None or not UNSTABLE_TESTS.is_file():
        return []
    listed = json.loads(UNSTABLE_TESTS.read_text(encoding="utf-8"))
    return sorted(listed.get(original.name, {}))


def project_env(root: Path | None = None, python: str | None = None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(SECRET_PREFIXES)}
    paths = []
    if root:
        editable = _editable_dirs(root, python) if python else []
        candidates = dict.fromkeys([root / "src", root, *editable])
        paths = [str(p) for p in candidates if p.is_dir()]
    if env.get("PYTHONPATH"):
        paths.append(env["PYTHONPATH"])
    if paths:
        env["PYTHONPATH"] = os.pathsep.join(paths)
    return env | {"PYTHONDONTWRITEBYTECODE": "1"}


def _editable_dirs(root: Path, python: str) -> list[Path]:
    """The folders that the environment's .pth files put on the import path and that
    are in the original repository, replaced by the same folders in root."""
    original = _original_repo(root)
    if original is None:
        return []
    dirs = []
    for path in _pth_dirs(python):
        try:
            dirs.append(root / path.resolve().relative_to(original))
        except ValueError:
            continue
    return dirs


def _original_repo(root: Path) -> Path | None:
    """The repository that the working copy (git worktree) came from, or root itself
    if it is the repository."""
    proc = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return None
    return Path(proc.stdout.strip()).resolve().parent


def _pth_dirs(python: str) -> list[Path]:
    proc = subprocess.run(
        [python, "-I", "-c", "import site; print('\\n'.join(site.getsitepackages()))"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return []
    dirs = []
    for site_dir in proc.stdout.splitlines():
        for pth in sorted(Path(site_dir).glob("*.pth")):
            for line in pth.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if line and not line.startswith(("#", "import ", "import\t")):
                    dirs.append(Path(site_dir, line))
    return dirs


def _parse_junit(report: Path) -> dict[str, str]:
    outcomes = {}
    for case in ET.parse(report).getroot().iter("testcase"):
        test_id = f"{case.get('classname')}::{case.get('name')}"
        outcome = "passed"
        for child in case:
            if child.tag in ("failure", "error", "skipped"):
                outcome = "failed" if child.tag == "failure" else child.tag
                break
        outcomes[test_id] = outcome
    return outcomes
