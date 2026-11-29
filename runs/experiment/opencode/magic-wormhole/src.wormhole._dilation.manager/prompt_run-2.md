Refactor the file src/wormhole/_dilation/manager.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Magic number
   - DPy: Magic number 32 used in got_verified_key.
   - scope: Dilator.got_verified_key
   - line: 1034

Only these occurrences are in scope. Edit the files in this repository directly.
