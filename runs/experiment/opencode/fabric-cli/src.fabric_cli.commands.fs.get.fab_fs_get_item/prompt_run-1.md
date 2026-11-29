Refactor the file src/fabric_cli/commands/fs/get/fab_fs_get_item.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method 'exec' has a cyclomatic complexity of 11, exceeding the max of 6.
   - scope: exec
   - lines: 16-72

Only these occurrences are in scope. Edit the files in this repository directly.
