Refactor the file src/fabric_cli/client/fab_api_utils.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long identifier
   - DPy: Identifier'_validate_success_and_print_on_verbose' exceeds the maximum length of 30 characters.
   - scope: _validate_success_and_print_on_verbose
   - line: 219

Only these occurrences are in scope. Edit the files in this repository directly.
