Refactor the file src/wormhole/_hints.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Empty catch block
   - DPy: Empty catch block found in endpoint_from_hint_obj.
   - scope: endpoint_from_hint_obj
   - line: 99

Only these occurrences are in scope. Edit the files in this repository directly.
