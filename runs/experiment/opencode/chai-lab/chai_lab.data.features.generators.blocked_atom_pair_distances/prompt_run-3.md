Refactor the file chai_lab/data/features/generators/blocked_atom_pair_distances.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long parameter list
   - DPy: _generate has 6 parameters, exceeding the max of 5.
   - scope: BlockedAtomPairDistogram._generate
   - lines: 130-151

Only these occurrences are in scope. Edit the files in this repository directly.
