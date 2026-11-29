Refactor the file src/fabric_cli/utils/fab_storage.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Empty catch block
   - DPy: Empty catch block found in _validate_json.
   - scope: _validate_json
   - line: 135

Only these occurrences are in scope. Edit the files in this repository directly.
