Refactor the file src/fabric_cli/core/fab_types.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Empty catch block
   - DPy: Empty catch block found in from_string.
   - scope: FabricElementType.from_string
   - line: 56

Only these occurrences are in scope. Edit the files in this repository directly.
