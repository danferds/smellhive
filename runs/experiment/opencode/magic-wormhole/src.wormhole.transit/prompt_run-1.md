Refactor the file src/wormhole/transit.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method '_dataReceived' has a cyclomatic complexity of 9, exceeding the max of 6.
   - scope: Connection._dataReceived
   - lines: 155-200

Only these occurrences are in scope. Edit the files in this repository directly.
