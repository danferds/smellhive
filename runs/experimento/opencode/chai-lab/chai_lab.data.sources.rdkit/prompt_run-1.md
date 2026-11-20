Refactor the file chai_lab/data/sources/rdkit.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long message chain
   - DPy: A long chain of attributes has 4 chains, more than the recommended 4 chains.
   - scope: RefConformerGenerator.__init__
   - line: 60

Only these occurrences are in scope. Edit the files in this repository directly.
