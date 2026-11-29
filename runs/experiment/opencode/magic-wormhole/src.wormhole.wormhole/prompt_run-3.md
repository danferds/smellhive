Refactor the file src/wormhole/wormhole.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long parameter list
   - DPy: create has 12 parameters, exceeding the max of 5.
   - scope: create
   - lines: 259-301

Only these occurrences are in scope. Edit the files in this repository directly.
