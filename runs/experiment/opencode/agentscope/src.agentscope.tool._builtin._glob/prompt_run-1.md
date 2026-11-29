Refactor the file src/agentscope/tool/_builtin/_glob.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long method
   - DPy: Method 'call' is too long (55 lines).
   - scope: Glob.call
   - lines: 206-304

Only these occurrences are in scope. Edit the files in this repository directly.
