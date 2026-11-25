import subprocess

from conftest import git, git_commit
from helpers import SERVICE

from smellhive.workspace_manager import WorkspaceManager, uncommitted_python


def test_worktree_starts_from_repo_head_and_is_removed(smelly_repo):
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=smelly_repo, capture_output=True, text=True
    ).stdout.strip()
    ws = WorkspaceManager.create(smelly_repo, SERVICE)
    assert ws.head() == head
    assert (ws.path / SERVICE).is_file()

    ws.remove()
    assert not ws.path.exists()
    worktrees = subprocess.run(
        ["git", "worktree", "list"], cwd=smelly_repo, capture_output=True, text=True
    ).stdout
    assert len(worktrees.splitlines()) == 1


def test_python_files_generated_by_the_install_are_copied(smelly_repo):
    (smelly_repo / ".gitignore").write_text("_version.py\nbuild/\n")
    git_commit(smelly_repo, "ignore the generated files")
    (smelly_repo / "orders" / "_version.py").write_text("VERSION = '1.0'\n")
    (smelly_repo / "build").mkdir()
    (smelly_repo / "build" / "generated.py").write_text("X = 1\n")

    with WorkspaceManager.create(smelly_repo, SERVICE) as ws:
        version = ws.path / "orders" / "_version.py"
        assert version.read_text() == "VERSION = '1.0'\n"
        assert not (ws.path / "build").exists()
        assert ws.changed_files() == []
        ws.restore()
        assert version.is_file()


def test_commit_and_diff_do_not_touch_original_repo(workspace, smelly_repo):
    original = (smelly_repo / SERVICE).read_bytes()
    target = workspace.path / SERVICE
    target.write_text(target.read_text("utf-8").replace("2.5", "2.75"), "utf-8")
    assert workspace.changed_files() == [SERVICE]

    base = workspace.head()
    head = workspace.commit("Magic number", [SERVICE])
    patch = workspace.diff(base, head)
    assert "-    return weight * 2.5 + 10" in patch
    assert "+    return weight * 2.75 + 10" in patch
    assert workspace.changed_files() == []
    assert (smelly_repo / SERVICE).read_bytes() == original


def test_restore_discards_changes_and_new_files(workspace):
    target = workspace.path / SERVICE
    before = target.read_bytes()
    target.write_text("broken(", "utf-8")
    (workspace.path / "orders" / "new.py").write_text("X = 1\n", "utf-8")

    workspace.restore()
    assert target.read_bytes() == before
    assert not (workspace.path / "orders" / "new.py").exists()
    assert workspace.changed_files() == []


def test_pristine_suspends_uncommitted_changes(workspace):
    target = workspace.path / SERVICE
    before = target.read_bytes()
    target.write_bytes(before + b"\nX = 1\n")
    (workspace.path / "new.py").write_text("Y = 2\n", "utf-8")

    with workspace.pristine():
        assert target.read_bytes() == before
        assert not (workspace.path / "new.py").exists()
    assert target.read_bytes() == before + b"\nX = 1\n"
    assert (workspace.path / "new.py").exists()


def _branches(repo):
    return subprocess.run(
        ["git", "branch", "--format=%(refname:short)"],
        cwd=repo,
        capture_output=True,
        text=True,
    ).stdout.split()


def test_each_run_gets_a_numbered_branch_per_file(smelly_repo):
    with WorkspaceManager.create(smelly_repo, SERVICE) as first:
        assert first.branch == "refactor/orders.service/run-1"
    with WorkspaceManager.create(smelly_repo, SERVICE) as second:
        assert second.branch == "refactor/orders.service/run-2"
    with WorkspaceManager.create(smelly_repo, "orders/models.py") as other:
        assert other.branch == "refactor/orders.models/run-1"


def test_other_prefix_numbers_its_branches_separately(smelly_repo):
    with WorkspaceManager.create(smelly_repo, SERVICE):
        pass
    with WorkspaceManager.create(smelly_repo, SERVICE, prefix="opencode") as ws:
        assert ws.branch == "opencode/orders.service/run-1"


def test_branch_keeps_the_refactoring_after_removal(smelly_repo):
    current = subprocess.run(
        ["git", "branch", "--show-current"],
        cwd=smelly_repo,
        capture_output=True,
        text=True,
    ).stdout.strip()
    with WorkspaceManager.create(smelly_repo, SERVICE) as ws:
        target = ws.path / SERVICE
        target.write_text(target.read_text("utf-8").replace("2.5", "2.75"), "utf-8")
        ws.commit("Magic number:shipping_cost:32:2.5", [SERVICE])

    assert "refactor/orders.service/run-1" in _branches(smelly_repo)
    refactored = subprocess.run(
        ["git", "show", f"refactor/orders.service/run-1:{SERVICE}"],
        cwd=smelly_repo,
        capture_output=True,
        text=True,
    ).stdout
    assert "weight * 2.75 + 10" in refactored
    # the user's checkout stays on the same branch and with the original code
    after = subprocess.run(
        ["git", "branch", "--show-current"],
        cwd=smelly_repo,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert after == current
    assert "weight * 2.5 + 10" in (smelly_repo / SERVICE).read_text("utf-8")


def test_uncommitted_python_files_are_listed(smelly_repo):
    assert uncommitted_python(smelly_repo) == []
    (smelly_repo / SERVICE).write_text("# changed\n", encoding="utf-8")
    (smelly_repo / "orders" / "new.py").write_text("X = 1\n", encoding="utf-8")
    (smelly_repo / "NOTES.md").write_text("only text\n", encoding="utf-8")
    git(smelly_repo, "mv", "orders/models.py", "orders/entities.py")

    assert uncommitted_python(smelly_repo) == [
        "orders/entities.py",
        "orders/new.py",
        SERVICE,
    ]
