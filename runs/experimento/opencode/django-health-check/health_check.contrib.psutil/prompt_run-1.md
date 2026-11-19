Refactor the file health_check/contrib/psutil.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Magic number
   - DPy: Magic number 3 used in run.
   - scope: Memory.run
   - line: 132

2. Complex method
   - DPy: Method 'run' has a cyclomatic complexity of 11, exceeding the max of 6.
   - scope: Temperature.run
   - lines: 165-193

Only these occurrences are in scope. Edit the files in this repository directly.
