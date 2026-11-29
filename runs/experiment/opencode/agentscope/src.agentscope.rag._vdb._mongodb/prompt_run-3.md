Refactor the file src/agentscope/rag/_vdb/_mongodb.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long message chain
   - DPy: A long chain of attributes has 5 chains, more than the recommended 4 chains.
   - scope: MongoDBStore.list_chunks
   - line: 507

Only these occurrences are in scope. Edit the files in this repository directly.
