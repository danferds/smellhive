Refactor the file src/wormhole/_version.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long parameter list
   - DPy: run_command has 6 parameters, exceeding the max of 5.
   - scope: run_command
   - lines: 79-124

2. Long message chain
   - DPy: A long chain of attributes has 4 chains, more than the recommended 4 chains.
   - scope: git_pieces_from_vcs
   - line: 383

Only these occurrences are in scope. Edit the files in this repository directly.
