Refactor the file src/testfixtures/datetime.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Magic number
   - DPy: Magic number 7 used in mock_datetime.
   - scope: mock_datetime
   - line: 313

Only these occurrences are in scope. Edit the files in this repository directly.
