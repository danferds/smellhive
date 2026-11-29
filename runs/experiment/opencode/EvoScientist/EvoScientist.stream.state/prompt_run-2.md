Refactor the file EvoScientist/stream/state.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long method
   - DPy: Method 'handle_event' is too long (155 lines).
   - scope: StreamState.handle_event
   - lines: 152-309

Only these occurrences are in scope. Edit the files in this repository directly.
