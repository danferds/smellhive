Refactor the file EvoScientist/middleware/memory.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long parameter list
   - DPy: create_memory_middleware has 9 parameters, exceeding the max of 5.
   - scope: create_memory_middleware
   - lines: 620-645

Only these occurrences are in scope. Edit the files in this repository directly.
