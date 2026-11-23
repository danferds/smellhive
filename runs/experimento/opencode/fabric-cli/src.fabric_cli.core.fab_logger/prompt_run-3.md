Refactor the file src/fabric_cli/core/fab_logger.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long parameter list
   - DPy: log_debug_http_request has 8 parameters, exceeding the max of 5.
   - scope: log_debug_http_request
   - lines: 51-95

Only these occurrences are in scope. Edit the files in this repository directly.
