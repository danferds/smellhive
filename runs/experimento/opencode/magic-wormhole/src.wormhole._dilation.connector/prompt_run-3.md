Refactor the file src/wormhole/_dilation/connector.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long Lambda Function
   - DPy: A Lambda with 98 chars in _schedule_connection exceeds the maximum length of 80 characters.
   - scope: Connector._schedule_connection
   - line: 310

Only these occurrences are in scope. Edit the files in this repository directly.
