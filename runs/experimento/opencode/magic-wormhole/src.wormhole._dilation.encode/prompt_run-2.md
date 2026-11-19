Refactor the file src/wormhole/_dilation/encode.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Magic number
   - DPy: Magic number 2 used in to_be4.
   - scope: to_be4
   - line: 8

Only these occurrences are in scope. Edit the files in this repository directly.
