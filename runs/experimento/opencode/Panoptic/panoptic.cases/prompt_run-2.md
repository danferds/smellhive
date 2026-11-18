Refactor the file panoptic/cases.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long method
   - DPy: Method 'parse_cases' is too long (58 lines).
   - scope: parse_cases
   - lines: 62-130

2. Long statement
   - DPy: A line with 114 chars in parse_cases exceeds the maximum length of 100 characters.
   - scope: parse_cases
   - line: 89

Only these occurrences are in scope. Edit the files in this repository directly.
