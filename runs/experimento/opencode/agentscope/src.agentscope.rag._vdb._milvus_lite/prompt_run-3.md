Refactor the file src/agentscope/rag/_vdb/_milvus_lite.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long statement
   - DPy: A statement with 128 chars in delete exceeds the maximum length of 100 characters.
   - scope: MilvusLiteStore.delete
   - line: 265

Only these occurrences are in scope. Edit the files in this repository directly.
