Refactor the file src/agentscope/tool/_adapters.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex conditional
   - DPy: A conditional in __init__ has 3 conditions, more than the recommended 2 conditions.
   - scope: MCPTool.__init__
   - line: 280

Only these occurrences are in scope. Edit the files in this repository directly.
