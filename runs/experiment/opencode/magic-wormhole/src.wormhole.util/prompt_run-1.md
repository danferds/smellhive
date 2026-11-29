Refactor the file src/wormhole/util.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long statement
   - DPy: A line with 130 chars in __call__ exceeds the maximum length of 100 characters.
   - scope: _ProvidesValidator.__call__
   - line: 92

Only these occurrences are in scope. Edit the files in this repository directly.
