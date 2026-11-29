Refactor the file bot/exts/info/doc/_parsing.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Magic number
   - DPy: Magic number 3 used in _get_truncated_description.
   - scope: _get_truncated_description
   - line: 183

Only these occurrences are in scope. Edit the files in this repository directly.
