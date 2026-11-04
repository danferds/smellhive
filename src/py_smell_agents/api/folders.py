"""Pastas do computador onde a API roda, para escolher o repositório na interface."""

import os
import stat
from pathlib import Path

from py_smell_agents.api.models import Folder, FolderList
from py_smell_agents.project_index import SKIP_DIRS

HIDDEN = getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 0) | getattr(
    stat, "FILE_ATTRIBUTE_SYSTEM", 0
)


def list_folders(path: str | None) -> FolderList:
    if not path:
        drives = os.listdrives() if hasattr(os, "listdrives") else ["/"]
        roots = [Path.home(), *map(Path, drives)]
        return FolderList(folders=[_folder(root, root.as_posix()) for root in roots])
    folder = Path(path).resolve()
    if not folder.is_dir():
        raise NotADirectoryError(path)
    children = sorted(
        (child for child in folder.iterdir() if _visible(child)),
        key=lambda child: child.name.lower(),
    )
    return FolderList(
        path=folder.as_posix(),
        parent=folder.parent.as_posix() if folder.parent != folder else None,
        is_repo=_is_repo(folder),
        folders=[_folder(child, child.name) for child in children],
    )


def _folder(path: Path, name: str) -> Folder:
    return Folder(name=name, path=path.as_posix(), is_repo=_is_repo(path))


def _visible(path: Path) -> bool:
    if path.name.startswith((".", "$")) or path.name in SKIP_DIRS:
        return False
    try:
        if getattr(path.lstat(), "st_file_attributes", 0) & HIDDEN:
            return False
        return path.is_dir()
    except OSError:
        return False


def _is_repo(path: Path) -> bool:
    try:
        return (path / ".git").exists()
    except OSError:
        return False
