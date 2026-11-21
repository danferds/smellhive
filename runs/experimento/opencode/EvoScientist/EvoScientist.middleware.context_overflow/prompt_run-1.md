Refactor the file EvoScientist/middleware/context_overflow.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long identifier
   - DPy: Identifier'ContextOverflowMapperMiddleware' exceeds the maximum length of 30 characters.
   - scope: class ContextOverflowMapperMiddleware
   - line: 24

Only these occurrences are in scope. Edit the files in this repository directly.
