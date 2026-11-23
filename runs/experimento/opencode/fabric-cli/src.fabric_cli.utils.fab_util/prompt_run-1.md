Refactor the file src/fabric_cli/utils/fab_util.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Empty catch block
   - DPy: Empty catch block found in try_get_json_value_from_string.
   - scope: try_get_json_value_from_string
   - line: 189

Only these occurrences are in scope. Edit the files in this repository directly.
