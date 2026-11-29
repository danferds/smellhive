Refactor the file panoptic/network.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Empty catch block
   - DPy: Empty catch block found in fetch.
   - scope: NetworkClient.fetch
   - line: 94

Only these occurrences are in scope. Edit the files in this repository directly.
