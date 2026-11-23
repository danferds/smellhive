Refactor the file src/fabric_cli/commands/fs/fab_fs_ln.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex conditional
   - DPy: A conditional in exec_command has 3 conditions, more than the recommended 2 conditions.
   - scope: exec_command
   - line: 47

Only these occurrences are in scope. Edit the files in this repository directly.
