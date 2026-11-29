Refactor the file src/agentscope/workspace/_bubblewrap/_bubblewrap_workspace.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Magic number
   - DPy: Magic number 5.0 used in _probe_bubblewrap.
   - scope: BubblewrapWorkspace._probe_bubblewrap
   - line: 483

Only these occurrences are in scope. Edit the files in this repository directly.
