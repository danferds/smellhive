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
    def __init__(self, repo: Path, path: Path, module: str, run: int):
        self.repo = repo
        self.path = path
        self.module = module  # ex.: orders.service
        self.run = run  # número da execução para esse arquivo

    @property
    def branch(self) -> str:
        return branch_name(self.module, self.run)

    @classmethod
    def create(cls, repo_path: str | Path, target_file: str) -> "WorkspaceManager":
        repo = Path(_git(Path(repo_path), "rev-parse", "--show-toplevel").strip())
        module, run = next_run(repo, target_file)
        path = Path(tempfile.mkdtemp(prefix="py-smell-")) / "worktree"
        branch = branch_name(module, run)
        _git(repo, "worktree", "add", "-q", "-b", branch, str(path), "HEAD")
        return cls(repo.resolve(), path.resolve(), module, run)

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


def branch_name(module: str, run: int) -> str:
    return f"refactor/{module}/run-{run}"


def next_run(repo: Path, target_file: str) -> tuple[str, int]:
    """Módulo do arquivo e número da próxima execução, seguindo os branches
    refactor/<módulo>/run-<n> já existentes."""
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
    run = max(runs, default=0) + 1
    _git(repo, "check-ref-format", "--branch", branch_name(module, run))
    return module, run


def uncommitted_python(repo: str | Path) -> list[str]:
    """Arquivos Python modificados, novos ou removidos que ainda não estão no
    último commit. A execução parte do último commit, então essas mudanças não
    entrariam na refatoração."""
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
            next(entries, None)  # o caminho de origem vem na entrada seguinte
        if path.endswith(".py"):
            files.append(path)
    return sorted(files)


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
