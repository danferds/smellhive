Refactor the file chai_lab/data/dataset/structure/all_atom_structure_context.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long method
   - DPy: Method 'merge' is too long (119 lines).
   - scope: AllAtomStructureContext.merge
   - lines: 361-494

2. Long statement
   - DPy: A statement with 114 chars in merge exceeds the maximum length of 100 characters.
   - scope: AllAtomStructureContext.merge
   - line: 425

Only these occurrences are in scope. Edit the files in this repository directly.
