Refactor the file src/fabric_cli/utils/fab_mem_store.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long identifier
   - DPy: Identifier'_upsert_workspace_to_cache_list' exceeds the maximum length of 30 characters.
   - scope: _upsert_workspace_to_cache_list
   - line: 102

Only these occurrences are in scope. Edit the files in this repository directly.
