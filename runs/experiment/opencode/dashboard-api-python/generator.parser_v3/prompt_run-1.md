Refactor the file generator/parser_v3.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method 'resolve_ref' has a cyclomatic complexity of 8, exceeding the max of 6.
   - scope: resolve_ref
   - lines: 22-75

Only these occurrences are in scope. Edit the files in this repository directly.
