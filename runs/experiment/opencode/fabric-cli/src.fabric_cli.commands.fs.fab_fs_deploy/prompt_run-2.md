Refactor the file src/fabric_cli/commands/fs/fab_fs_deploy.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long statement
   - DPy: A line with 134 chars in exec_command exceeds the maximum length of 100 characters.
   - scope: exec_command
   - line: 13

Only these occurrences are in scope. Edit the files in this repository directly.
