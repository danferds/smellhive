Refactor the file src/fabric_cli/commands/fs/fab_fs_mkdir.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Missing default
   - DPy: Missing default case in _mkdir_virtual_item.
   - scope: _mkdir_virtual_item
   - line: 96

Only these occurrences are in scope. Edit the files in this repository directly.
