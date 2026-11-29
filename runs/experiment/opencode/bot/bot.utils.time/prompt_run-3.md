Refactor the file bot/utils/time.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long method
   - DPy: Method 'humanize_delta' is too long (45 lines).
   - scope: humanize_delta
   - lines: 129-241

Only these occurrences are in scope. Edit the files in this repository directly.
