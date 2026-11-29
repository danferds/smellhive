Refactor the file src/wormhole/tor_manager.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method 'get_tor' has a cyclomatic complexity of 10, exceeding the max of 6.
   - scope: get_tor
   - lines: 32-116

2. Long method
   - DPy: Method 'get_tor' is too long (46 lines).
   - scope: get_tor
   - lines: 32-116

Only these occurrences are in scope. Edit the files in this repository directly.
