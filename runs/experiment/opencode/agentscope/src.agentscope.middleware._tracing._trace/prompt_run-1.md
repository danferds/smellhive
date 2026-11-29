Refactor the file src/agentscope/middleware/_tracing/_trace.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long method
   - DPy: Method 'on_reply' is too long (100 lines).
   - scope: TracingMiddleware.on_reply
   - lines: 137-254

Only these occurrences are in scope. Edit the files in this repository directly.
