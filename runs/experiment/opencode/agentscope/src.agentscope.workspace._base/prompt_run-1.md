Refactor the file src/agentscope/workspace/_base.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex conditional
   - DPy: A conditional in _skill_partition has 3 conditions, more than the recommended 2 conditions.
   - scope: WorkspaceBase._skill_partition
   - line: 401

Only these occurrences are in scope. Edit the files in this repository directly.
