Refactor the file src/testfixtures/tempdirectory.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Missing default
   - DPy: Missing default case in _join.
   - scope: _TempDir._join
   - line: 260

2. Long message chain
   - DPy: A long chain of attributes has 4 chains, more than the recommended 4 chains.
   - scope: _TempDir._join
   - line: 272

Only these occurrences are in scope. Edit the files in this repository directly.
