"""RevertRefactoring: undoes a failed attempt.

The worktree goes back to the last commit, that is, to the original code with the
occurrences already resolved in this run.
"""

from smellhive.workspace_manager import WorkspaceManager


def revert_refactoring(workspace: WorkspaceManager) -> list[str]:
    """Restore the worktree and return the files that were reverted."""
    reverted = workspace.changed_files()
    workspace.restore()
    return reverted
