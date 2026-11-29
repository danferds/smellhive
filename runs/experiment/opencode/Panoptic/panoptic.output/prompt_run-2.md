Refactor the file panoptic/output.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Empty catch block
   - DPy: Empty catch block found in _redact_field.
   - scope: _redact_field
   - line: 63

2. Magic number
   - DPy: Magic number 2 used in write_results.
   - scope: JsonFormatter.write_results
   - line: 226

Only these occurrences are in scope. Edit the files in this repository directly.
