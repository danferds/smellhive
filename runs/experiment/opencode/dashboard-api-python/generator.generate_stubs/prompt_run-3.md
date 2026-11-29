Refactor the file generator/generate_stubs.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long method
   - DPy: Method 'generate_stub_modules' is too long (74 lines).
   - scope: generate_stub_modules
   - lines: 61-141

Only these occurrences are in scope. Edit the files in this repository directly.
