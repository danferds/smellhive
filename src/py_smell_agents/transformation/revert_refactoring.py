"""RevertRefactoring: desfaz uma tentativa que falhou.

O worktree volta ao último commit, ou seja, ao código original com as
ocorrências já resolvidas nesta execução.
"""

from py_smell_agents.workspace_manager import WorkspaceManager


def revert_refactoring(workspace: WorkspaceManager) -> list[str]:
    """Restaura o worktree e retorna os arquivos que foram desfeitos."""
    reverted = workspace.changed_files()
    workspace.restore()
    return reverted
