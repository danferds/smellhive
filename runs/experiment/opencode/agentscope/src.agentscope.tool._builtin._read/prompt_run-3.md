Refactor the file src/agentscope/tool/_builtin/_read.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long statement
   - DPy: A line with 173 chars in description exceeds the maximum length of 100 characters.
   - scope: Read.description
   - line: 107

Only these occurrences are in scope. Edit the files in this repository directly.
