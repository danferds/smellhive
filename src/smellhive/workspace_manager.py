"""WorkspaceManager: temporary working copy of the target project (git worktree).

Each run refactors a worktree created from the project's current commit, on its
own branch: refactor/<module>/run-<n>, for example refactor/orders.service/run-1.
Each resolved occurrence becomes a commit on that branch, which the diff comes
from. At the end, the worktree is removed and the branch stays in the repository
with the refactored file.
"""

import re
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

GIT_CONFIG = [
    "-c",
    "user.name=smellhive",
    "-c",
    "user.email=smellhive@localhost",
    "-c",
    "commit.gpgsign=false",
]


class WorkspaceManager:
    def __init__(
        self, repo: Path, path: Path, module: str, run: int, prefix: str = "refactor"
    ):
        self.repo = repo
        self.path = path
        self.module = module  # e.g. orders.service
        self.run = run  # number of the run for this file
        self.prefix = prefix  # first part of the branch: refactor/<module>/run-<n>

    @property
    def branch(self) -> str:
        return branch_name(self.module, self.run, self.prefix)

    @classmethod
    def create(
        cls, repo_path: str | Path, target_file: str, prefix: str = "refactor"
    ) -> "WorkspaceManager":
        repo = Path(_git(Path(repo_path), "rev-parse", "--show-toplevel").strip())
        module, run = next_run(repo, target_file, prefix)
        path = Path(tempfile.mkdtemp(prefix="smellhive-")) / "worktree"
        branch = branch_name(module, run, prefix)
        _git(repo, "worktree", "add", "-q", "-b", branch, str(path), "HEAD")
        _copy_ignored_python(repo, path)
        return cls(repo.resolve(), path.resolve(), module, run, prefix)

    def head(self) -> str:
        return _git(self.path, "rev-parse", "HEAD").strip()

    def changed_files(self) -> list[str]:
        """Files changed or created since the last commit."""
        out = _git(self.path, "status", "--porcelain", "-z", "--untracked-files=all")
        return sorted(entry[3:] for entry in out.split("\0") if entry)

    def commit(self, message: str, files: list[str]) -> str:
        _git(self.path, "add", "--", *files)
        _git(self.path, *GIT_CONFIG, "commit", "--no-verify", "-q", "-m", message)
        return self.head()

    def diff(self, base: str, head: str = "HEAD") -> str:
        return _git(self.path, "diff", base, head)

    def restore(self) -> None:
        """Go back to the last commit and delete the files created after it."""
        _git(self.path, "reset", "--hard", "-q", "HEAD")
        _git(self.path, "clean", "-fdq")

    @contextmanager
    def pristine(self):
        """Set aside the uncommitted changes while the block runs."""
        changed = self.changed_files()
        saved = {
            f: (self.path / f).read_bytes()
            for f in changed
            if (self.path / f).is_file()
        }
        self.restore()
        try:
            yield
        finally:
            self.restore()
            for f, data in saved.items():
                (self.path / f).parent.mkdir(parents=True, exist_ok=True)
                (self.path / f).write_bytes(data)
            for f in set(changed) - saved.keys():
                (self.path / f).unlink(missing_ok=True)

    def remove(self) -> None:
        """Remove the worktree; the branch, with its commits, stays in the repository.
        Uncommitted changes (from an interrupted attempt) are discarded."""
        _git(self.repo, "worktree", "remove", "--force", str(self.path))
        shutil.rmtree(self.path.parent, ignore_errors=True)

    def __enter__(self) -> "WorkspaceManager":
        return self

    def __exit__(self, *exc) -> None:
        self.remove()


def branch_name(module: str, run: int, prefix: str = "refactor") -> str:
    return f"{prefix}/{module}/run-{run}"


def module_name(target_file: str | Path) -> str:
    """Module name used in the branches and in runs/: orders/service.py ->
    orders.service."""
    return Path(target_file).with_suffix("").as_posix().replace("/", ".")


def next_run(repo: Path, target_file: str, prefix: str = "refactor") -> tuple[str, int]:
    """Module of the file and number of the next run, following the existing
    <prefix>/<module>/run-<n> branches."""
    module = module_name(target_file)
    base = f"{prefix}/{module}/"
    refs = _git(repo, "for-each-ref", "--format=%(refname:short)", f"refs/heads/{base}")
    runs = [
        int(m.group(1))
        for ref in refs.split()
        if (m := re.fullmatch(re.escape(base) + r"run-(\d+)", ref))
    ]
    run = max(runs, default=0) + 1
    _git(repo, "check-ref-format", "--branch", branch_name(module, run, prefix))
    return module, run


def uncommitted_python(repo: str | Path) -> list[str]:
    """Python files modified, added or removed that are not in the last commit yet.
    The run starts from the last commit, so the refactoring would not include
    these changes."""
    entries = iter(
        _git(
            Path(repo), "status", "--porcelain=v1", "-z", "--untracked-files=all"
        ).split("\0")
    )
    files = []
    for entry in entries:
        if not entry:
            continue
        status, path = entry[:2], entry[3:]
        if "R" in status or "C" in status:
            next(entries, None)  # the source path comes in the next entry
        if path.endswith(".py"):
            files.append(path)
    return sorted(files)


def _copy_ignored_python(repo: Path, worktree: Path) -> None:
    """Copy to the worktree the .py files that git ignores in versioned folders, such
    as the _version.py that setuptools-scm generates during installation: without
    them, the package may fail to import."""
    out = _git(
        repo,
        "ls-files",
        "-z",
        "--others",
        "--ignored",
        "--exclude-standard",
        "--directory",
    )
    for name in out.split("\0"):
        if name.endswith(".py"):
            target = worktree / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(repo / name, target)


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout
