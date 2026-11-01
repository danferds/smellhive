"""WorkspaceManager: cópia de trabalho temporária do projeto alvo (git worktree).

Cada execução refatora um worktree criado a partir do commit atual do projeto,
num branch próprio: refactor/<módulo>/run-<n>, por exemplo
refactor/orders.service/run-1. Cada ocorrência resolvida vira um commit nesse
branch, de onde sai o diff. No fim, o worktree é removido e o branch fica no
repositório com o arquivo refatorado.
"""

import re
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

GIT_CONFIG = [
    "-c",
    "user.name=py-smell-agents",
    "-c",
    "user.email=py-smell-agents@localhost",
    "-c",
    "commit.gpgsign=false",
]


class WorkspaceManager:
    def __init__(self, repo: Path, path: Path, branch: str):
        self.repo = repo
        self.path = path
        self.branch = branch

    @classmethod
    def create(cls, repo_path: str | Path, target_file: str) -> "WorkspaceManager":
        repo = Path(_git(Path(repo_path), "rev-parse", "--show-toplevel").strip())
        branch = next_branch(repo, target_file)
        path = Path(tempfile.mkdtemp(prefix="py-smell-")) / "worktree"
        _git(repo, "worktree", "add", "-q", "-b", branch, str(path), "HEAD")
        return cls(repo.resolve(), path.resolve(), branch)

    def head(self) -> str:
        return _git(self.path, "rev-parse", "HEAD").strip()

    def changed_files(self) -> list[str]:
        """Arquivos alterados ou criados desde o último commit."""
        out = _git(self.path, "status", "--porcelain", "-z", "--untracked-files=all")
        return sorted(entry[3:] for entry in out.split("\0") if entry)

    def commit(self, message: str, files: list[str]) -> str:
        _git(self.path, "add", "--", *files)
        _git(self.path, *GIT_CONFIG, "commit", "--no-verify", "-q", "-m", message)
        return self.head()

    def diff(self, base: str, head: str = "HEAD") -> str:
        return _git(self.path, "diff", base, head)

    def restore(self) -> None:
        """Volta ao último commit e apaga os arquivos criados depois dele."""
        _git(self.path, "reset", "--hard", "-q", "HEAD")
        _git(self.path, "clean", "-fdq")

    @contextmanager
    def pristine(self):
        """Suspende as alterações não commitadas enquanto o bloco executa."""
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
        """Remove o worktree; o branch, com os commits, continua no repositório.
        Alterações não commitadas (tentativa interrompida) são descartadas."""
        _git(self.repo, "worktree", "remove", "--force", str(self.path))
        shutil.rmtree(self.path.parent, ignore_errors=True)

    def __enter__(self) -> "WorkspaceManager":
        return self

    def __exit__(self, *exc) -> None:
        self.remove()


def next_branch(repo: Path, target_file: str) -> str:
    """refactor/<módulo>/run-<n>, com n seguindo as execuções já feitas."""
    module = Path(target_file).with_suffix("").as_posix().replace("/", ".")
    prefix = f"refactor/{module}/"
    refs = _git(
        repo, "for-each-ref", "--format=%(refname:short)", f"refs/heads/{prefix}"
    )
    runs = [
        int(m.group(1))
        for ref in refs.split()
        if (m := re.fullmatch(re.escape(prefix) + r"run-(\d+)", ref))
    ]
    branch = f"{prefix}run-{max(runs, default=0) + 1}"
    _git(repo, "check-ref-format", "--branch", branch)
    return branch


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
        raise RuntimeError(f"git {' '.join(args)} falhou: {proc.stderr.strip()}")
    return proc.stdout
