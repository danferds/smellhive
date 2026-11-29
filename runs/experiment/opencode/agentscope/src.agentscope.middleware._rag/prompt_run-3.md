Refactor the file src/agentscope/middleware/_rag.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long parameter list
   - DPy: __init__ has 6 parameters, exceeding the max of 5.
   - scope: _SearchKnowledgeTool.__init__
   - lines: 148-188

2. Long method
   - DPy: Method '_search_across' is too long (42 lines).
   - scope: _search_across
   - lines: 351-445

Only these occurrences are in scope. Edit the files in this repository directly.
