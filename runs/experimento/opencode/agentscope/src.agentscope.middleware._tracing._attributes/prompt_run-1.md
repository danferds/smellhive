Refactor the file src/agentscope/middleware/_tracing/_attributes.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long identifier
   - DPy: Identifier'AGENTSCOPE_EXTERNAL_EXECUTION_PENDING_TOOLS' exceeds the maximum length of 30 characters.
   - scope: class SpanAttributes
   - line: 8

Only these occurrences are in scope. Edit the files in this repository directly.
